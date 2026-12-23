from datetime import datetime, timedelta, timezone
import math
from typing import Annotated, Literal
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from app.core.accounts import Diet, Profile, current_user, database, save_profile

Quantity = Annotated[int, Field(ge=1, le=100)]
Allergen = Literal["peanut", "tree_nut", "egg", "dairy", "gluten", "soy", "shellfish"]


class Exclusions(BaseModel):
    allergens: list[str]
    removed: list[str]


class Preferences(BaseModel):
    city: str
    diet: Diet
    budget: int
    allergens: list[str]


class PreferenceChange(BaseModel):
    profile: Preferences
    removed: list[str]


class Dish(BaseModel):
    dish_id: str
    name: str
    restaurant_id: str
    restaurant: str
    cuisine: str
    rating: float
    price: float
    eta_minutes: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    spice_level: int
    is_open: bool
    quantity: int = 1


class Menu(BaseModel):
    dishes: list[Dish]


class DishNames(BaseModel):
    names: list[str]


class Basket(BaseModel):
    items: list[Dish]
    total: float
    address: str
    extra_confirmation_required: bool
    confirmation_id: UUID | None = None


# Offsets from checkout are shared by the simulator, cancellation and SSE.
STAGES = (
    (timedelta(0), "PLACED"),
    (timedelta(seconds=5), "ACCEPTED"),
    (timedelta(seconds=10), "PREPARING"),
    (timedelta(seconds=130), "OUT_FOR_DELIVERY"),
    (timedelta(minutes=4), "DELIVERED"),
)


class Order(BaseModel):
    order_id: UUID
    status: str
    placed_at: datetime
    delivery_at: datetime
    can_cancel: bool
    cart: Basket


class OrderHistory(BaseModel):
    server_time: datetime
    orders: list[Order]


def compatible(row, user):
    if set(row["allergens"]).intersection(user["allergens"]):
        return False
    if user["diet"] == "jain":
        return row["jain_friendly"] and row["veg_type"] == "veg"
    if user["diet"] == "eggetarian":
        return row["veg_type"] != "nonveg"
    return row["veg_type"] == user["diet"]


def eta(row, user):
    north = row["lat"] - user["lat"]
    east = (row["lng"] - user["lng"]) * math.cos(math.radians(user["lat"]))
    distance_km = 111.2 * math.hypot(north, east)
    return row["prep_minutes"] + math.ceil(distance_km * 3)


def catalogue(db, restaurant_id=None, dish_id=None):
    user = current_user.get()
    query = """
        SELECT d.id AS dish_id,d.name,d.restaurant_id,d.veg_type,d.jain_friendly,
               d.allergens,d.spice_level,d.price_paise,d.prep_minutes,
               r.name AS restaurant,r.cuisine,r.rating,r.is_open,r.lat,r.lng
        FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id WHERE r.city=%s
    """
    params = [user["city"]]
    if restaurant_id:
        query += " AND r.id=%s"
        params.append(restaurant_id)
    if dish_id:
        query += " AND d.id=%s"
        params.append(dish_id)
    for row in db.execute(query + " ORDER BY d.id FOR SHARE", params):
        if compatible(row, user):
            yield Dish(**row, price=row["price_paise"] / 100, eta_minutes=eta(row, user))


def list_dish_names() -> DishNames:
    """List distinct local dish names for interpreting preferences, without descriptions."""
    with database() as db:
        names = {dish.name.split(" (")[0] for dish in catalogue(db) if dish.is_open}
    return DishNames(names=sorted(names))


def search_restaurants(query: str = "", cuisine: str = "", veg: bool = False,
                       max_price: float | None = None, min_rating: float = 0,
                       max_eta: int | None = None, min_spice: int = 0, max_spice: int = 5,
                       preferred_names: list[str] | None = None,
                       limit: Annotated[int, Field(ge=1, le=500)] = 20) -> Menu:
    """Search dishes. Prices in rupees, ETA in minutes. preferred_names ranks soft preferences."""
    user = current_user.get()
    budget = user["budget"]
    if max_price is not None:
        budget = min(budget, max_price)
    with database() as db:
        matches = [
            dish for dish in catalogue(db)
            if dish.is_open and dish.price <= budget and dish.rating >= min_rating
            and (not veg or dish.veg_type == "veg")
            and (max_eta is None or dish.eta_minutes <= max_eta)
            and min_spice <= dish.spice_level <= max_spice
            and cuisine.casefold() in dish.cuisine.casefold()
            and query.casefold() in f"{dish.name} {dish.restaurant}".casefold()
        ]
    preferred = set(preferred_names or [])
    matches.sort(key=lambda d: (
        d.name.split(" (")[0] not in preferred,
        user["diet"] == "eggetarian" and d.veg_type != "egg",
        d.eta_minutes, d.price,
    ))
    # Reserve early slots for different cuisines and restaurants before truncating.
    seen_cuisines = set()
    seen_restaurants = set()
    first_choices, other_places, more_dishes = [], [], []
    for dish in matches:
        if dish.restaurant_id in seen_restaurants:
            more_dishes.append(dish)
        elif dish.cuisine in seen_cuisines:
            other_places.append(dish)
        else:
            first_choices.append(dish)
        seen_cuisines.add(dish.cuisine)
        seen_restaurants.add(dish.restaurant_id)
    return Menu(dishes=(first_choices + other_places + more_dishes)[:limit])


def get_menu(restaurant_id: str) -> Menu:
    """List local menu items compatible with the user's diet and allergies."""
    with database() as db:
        return Menu(dishes=list(catalogue(db, restaurant_id=restaurant_id)))


def lock_cart(db):
    user = current_user.get()
    uid = user["id"]
    db.execute("INSERT INTO carts(user_id) VALUES (%s) ON CONFLICT DO NOTHING", (uid,))
    version = db.execute("SELECT version FROM carts WHERE user_id=%s FOR UPDATE", (uid,)).fetchone()["version"]
    # A profile edit may have committed since this request was authenticated.
    user.update(db.execute("SELECT address,city,lat,lng,diet,allergens,budget FROM users WHERE id=%s",
                           (uid,)).fetchone())
    return version


def add_allergens(allergens: Annotated[list[Allergen], Field(min_length=1)]) -> Exclusions:
    """Add user-declared exclusions to the profile and remove conflicting cart items."""
    user = current_user.get()
    uid = user["id"]
    with database() as db:
        lock_cart(db)
        combined = sorted(set(user["allergens"]).union(allergens))
        if combined == sorted(user["allergens"]):
            return Exclusions(allergens=combined, removed=[])
        db.execute("UPDATE users SET allergens=%s WHERE id=%s", (combined, uid))
        removed = db.execute("""
            DELETE FROM cart_items c USING dishes d
            WHERE c.user_id=%s AND c.dish_id=d.id AND d.allergens && %s::text[]
            RETURNING d.name
        """, (uid, combined)).fetchall()
        db.execute("UPDATE carts SET version=version+1 WHERE user_id=%s", (uid,))
        return Exclusions(allergens=combined, removed=[row["name"] for row in removed])


def update_preferences(city: str | None = None, diet: Diet | None = None,
                       budget: Annotated[int, Field(gt=0, le=10000000)] | None = None,
                       exclude: list[Allergen] | None = None) -> PreferenceChange:
    """Save an explicit change to your defaults. Never use for a one-off meal request.
    Exclusions are additive. Recheck the cart and require a new preview after edits.
    """
    if city is None and diet is None and budget is None and not exclude:
        raise ValueError("Specify a preference to change")
    user = current_user.get()
    uid = user["id"]
    with database() as db:
        lock_cart(db)
        values = {**user, "allergens": sorted(set(user["allergens"]).union(exclude or []))}
        if city is not None and city.strip().casefold() != user["city"].casefold():
            # An old city's address and coordinates must not follow a city change.
            values.update(city=city, address="", lat=None, lng=None)
        if diet is not None:
            values["diet"] = diet
        if budget is not None:
            values["budget"] = budget
        saved = save_profile(db, Profile.model_validate(values))
        lines = db.execute("""
            SELECT c.dish_id, c.quantity, d.name, d.veg_type, d.jain_friendly,
                   d.allergens, d.price_paise, r.city, r.is_open
            FROM cart_items c JOIN dishes d ON d.id=c.dish_id
            JOIN restaurants r ON r.id=d.restaurant_id WHERE c.user_id=%s
        """, (uid,)).fetchall()
        keep = [line for line in lines if line["city"] == saved["city"]
                and line["is_open"] and compatible(line, saved)]
        # Do not choose on the user's behalf which items to keep over budget.
        if sum(line["price_paise"] * line["quantity"] for line in keep) > saved["budget"] * 100:
            keep = []
        removed = [line for line in lines if line not in keep]
        if removed:
            db.execute("DELETE FROM cart_items WHERE user_id=%s AND dish_id=ANY(%s)",
                       (uid, [line["dish_id"] for line in removed]))
        return PreferenceChange(profile=saved, removed=[line["name"] for line in removed])


def basket(db):
    user = current_user.get()
    items = []
    for line in db.execute("SELECT * FROM cart_items WHERE user_id=%s ORDER BY dish_id", (user["id"],)):
        dish = next(catalogue(db, dish_id=line["dish_id"]), None)
        if not dish or not dish.is_open:
            raise ValueError("Dish unavailable or incompatible with profile")
        dish.quantity = line["quantity"]
        items.append(dish)
    if len({item.restaurant_id for item in items}) > 1:
        raise ValueError("Choose one restaurant per order")
    total = sum(round(item.price * 100) * item.quantity for item in items) / 100
    if total > user["budget"]:
        raise ValueError(f"Total Rs {total} exceeds budget Rs {user['budget']}")
    return Basket(items=items, total=total, address=user["address"],
                  extra_confirmation_required=total > 2000)


def view_cart() -> Basket:
    """Read your current cart."""
    with database() as db:
        lock_cart(db)
        return basket(db)


def change(dish_id, quantity, replace=None):
    uid = current_user.get()["id"]
    with database() as db:
        lock_cart(db)
        if replace:
            removed = db.execute("DELETE FROM cart_items WHERE user_id=%s AND dish_id=%s",
                                 (uid, replace))
            if not removed.rowcount:
                raise ValueError("Item missing from cart")
        if quantity:
            if not dish_id or not next(catalogue(db, dish_id=dish_id), None):
                raise ValueError("Dish missing or incompatible with diet, allergens or city")
            db.execute("""
                INSERT INTO cart_items(user_id,dish_id,quantity) VALUES (%s,%s,%s)
                ON CONFLICT(user_id,dish_id) DO UPDATE SET quantity=cart_items.quantity+excluded.quantity
            """, (uid, dish_id, quantity))
        db.execute("UPDATE carts SET version=version+1 WHERE user_id=%s", (uid,))
        return basket(db)


def add_to_cart(dish_id: str, quantity: Quantity = 1) -> Basket:
    """Add servings of a dish to your cart."""
    return change(dish_id, quantity)


def edit_cart(dish_id: str, quantity: Annotated[int, Field(ge=0, le=100)],
              replacement_id: str | None = None) -> Basket:
    """Set quantity, use zero to remove, or supply replacement_id to swap."""
    return change(replacement_id or dish_id, quantity, dish_id)


def preview_order() -> Basket:
    """Issue a five-minute preview. Show it to the user and wait for explicit approval."""
    with database() as db:
        version = lock_cart(db)
        cart = basket(db)
        if not cart.items:
            raise ValueError("Cart is empty")
        preview = db.execute("""
            INSERT INTO order_confirmations(user_id,version,snapshot)
            VALUES (%s,%s,%s) RETURNING id
        """, (current_user.get()["id"], version, Jsonb(cart.model_dump()))).fetchone()
        cart.confirmation_id = preview["id"]
        return cart


def place_order(confirmation_id: UUID, confirm_high_value: bool = False) -> Order:
    """Submit an approved preview. Over Rs 2000, first submit with the flag false.
    After the additional confirmation prompt, ask the user again and submit true.
    """
    uid = current_user.get()["id"]
    with database() as db:
        version = lock_cart(db)
        cart = basket(db)
        snapshot = Jsonb(cart.model_dump())
        preview = (confirmation_id, uid, version, snapshot)
        if cart.extra_confirmation_required and not confirm_high_value:
            recorded = db.execute("""
                UPDATE order_confirmations SET first_approval_received=true
                WHERE id=%s AND user_id=%s AND version=%s AND snapshot=%s
                AND NOT used AND expires_at>clock_timestamp()
            """, preview)
            if not recorded.rowcount:
                raise ValueError("Preview missing, changed, used or expired")
            # Persist this stage before returning the existing MCP/HTTP prompt.
            db.commit()
            raise ValueError("Ask for additional confirmation above Rs 2000")
        used = db.execute("""
            UPDATE order_confirmations SET used=true WHERE id=%s AND user_id=%s
            AND version=%s AND snapshot=%s AND NOT used AND expires_at>clock_timestamp()
            AND (NOT %s OR first_approval_received)
        """, (*preview, cart.extra_confirmation_required))
        if not used.rowcount or not cart.items:
            raise ValueError("Preview missing, changed, used or expired")
        order = db.execute("""
            INSERT INTO orders(user_id,confirmation_id,snapshot) VALUES (%s,%s,%s) RETURNING *
        """, (uid, confirmation_id, snapshot)).fetchone()
        db.execute("DELETE FROM cart_items WHERE user_id=%s", (uid,))
        db.execute("UPDATE carts SET version=version+1 WHERE user_id=%s", (uid,))
        return describe_order(order, datetime.now(timezone.utc))


def describe_order(row, now):
    placed = row["placed_at"]
    elapsed = max(timedelta(0), now - placed)
    status = "CANCELLED" if row["cancelled"] else next(
        name for offset, name in reversed(STAGES) if elapsed >= offset
    )
    return Order(order_id=row["id"], status=status, cart=row["snapshot"],
                 placed_at=placed, delivery_at=placed + STAGES[-1][0],
                 can_cancel=status in {"PLACED", "ACCEPTED", "PREPARING"})


def list_orders() -> OrderHistory:
    """Show your active and past orders with receipts, newest first."""
    with database() as db:
        rows = db.execute("""
            SELECT id, placed_at, cancelled, snapshot FROM orders
            WHERE user_id=%s ORDER BY placed_at DESC, id DESC
        """, (current_user.get()["id"],)).fetchall()
    now = datetime.now(timezone.utc)
    return OrderHistory(server_time=now, orders=[describe_order(row, now) for row in rows])


def order_state(order_id, cancel=False):
    with database() as db:
        row = db.execute("SELECT * FROM orders WHERE id=%s AND user_id=%s FOR UPDATE",
                         (order_id, current_user.get()["id"])).fetchone()
        if not row:
            raise ValueError("Order unavailable")
        order = describe_order(row, datetime.now(timezone.utc))
        if cancel and not row["cancelled"]:
            if not order.can_cancel:
                raise ValueError("Too late to cancel")
            db.execute("UPDATE orders SET cancelled=true WHERE id=%s", (order_id,))
            row["cancelled"] = True
            return describe_order(row, datetime.now(timezone.utc))
        return order


def track_order(order_id: UUID) -> Order:
    """Track one of your own orders."""
    return order_state(order_id)


def cancel_order(order_id: UUID) -> Order:
    """Cancel an order before dispatch."""
    return order_state(order_id, cancel=True)
