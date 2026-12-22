from contextvars import ContextVar
from hashlib import sha256, scrypt
import os
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg import connect
from psycopg.rows import dict_row
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field, ConfigDict, StringConstraints

router = APIRouter()
current_user = ContextVar("current_user")
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


def database():
    return connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=10)


class Profile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    display_name: str | None = Field(None, min_length=1, max_length=60)
    city: str = Field(min_length=1, max_length=80)
    address: str = Field(default="", max_length=300)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=50)
    budget: int = Field(500, gt=0, le=10000000)


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=256)]


class Signup(Credentials, Profile):
    address: str = Field(min_length=1, max_length=300)


def password_hash(password, salt):
    return scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


def session(db, user_id):
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions (digest,user_id) VALUES (%s,%s)",
               (sha256(token.encode()).hexdigest(), user_id))
    return {"token": token}


def authenticate(token):
    with database() as db:
        return db.execute("""
            SELECT u.id, email, display_name, address, city, lat, lng, diet, allergens, budget
            FROM users u JOIN sessions s ON s.user_id=u.id
            WHERE digest=%s AND expires_at>now()
        """, (sha256(token.encode()).hexdigest(),)).fetchone()


def profile_values(db, profile):
    city = db.execute("""
        SELECT city, avg(lat) AS lat, avg(lng) AS lng FROM restaurants
        WHERE lower(city)=lower(%s) GROUP BY city
    """, (profile.city,)).fetchone()
    if not city or (profile.lat is None) != (profile.lng is None):
        raise ValueError("Choose a supported city and supply both coordinates or neither")
    aliases = {"peanuts": "peanut", "tree_nuts": "tree_nut", "eggs": "egg", "milk": "dairy"}
    allergens = [x.lower().replace(" ", "_").replace("-", "_") for x in profile.allergens]
    return (profile.address or city["city"], city["city"],
            city["lat"] if profile.lat is None else profile.lat,
            city["lng"] if profile.lng is None else profile.lng, profile.diet,
            [aliases.get(x, x) for x in allergens], profile.budget)


def create(profile, email=None, encoded=None):
    with database() as db:
        user = db.execute("""
            INSERT INTO users (email,password_hash,display_name,address,city,lat,lng,diet,allergens,budget)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
        """, (email, encoded, profile.display_name, *profile_values(db, profile))).fetchone()
        return session(db, user["id"])


@router.post("/api/eval/token")
def evaluation(profile: Profile):
    return create(profile)


@router.post("/api/signup")
def signup(data: Signup):
    salt = secrets.token_hex(16)
    try:
        return create(data, data.email.lower(), salt + ":" + password_hash(data.password, salt))
    except UniqueViolation:
        raise HTTPException(409, "Email already registered")


@router.post("/api/login")
def login(data: Credentials):
    with database() as db:
        user = db.execute("SELECT id,password_hash FROM users WHERE email=%s",
                          (data.email.lower(),)).fetchone()
        if user:
            salt, stored = user["password_hash"].split(":")
            if secrets.compare_digest(stored, password_hash(data.password, salt)):
                return session(db, user["id"])
        raise HTTPException(401, "Invalid credentials")


@router.get("/api/profile")
def profile(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return current_user.get()


@router.post("/api/logout", status_code=204)
def logout(request: Request):
    token = request.headers["authorization"].partition(" ")[2]
    with database() as db:
        db.execute("DELETE FROM sessions WHERE digest=%s AND user_id=%s",
                   (sha256(token.encode()).hexdigest(), current_user.get()["id"]))
    return Response(status_code=204)


def save_profile(db, data: Profile):
    """Invalidate previews and search filters in the same transaction as the edit."""
    uid = current_user.get()["id"]
    values = profile_values(db, data)
    db.execute("""
        INSERT INTO carts(user_id) VALUES (%s)
        ON CONFLICT (user_id) DO UPDATE SET version=carts.version+1
    """, (uid,))
    db.execute("UPDATE sessions SET last_search=NULL WHERE user_id=%s", (uid,))
    return db.execute("""
        UPDATE users SET display_name=COALESCE(%s,display_name),
            address=%s,city=%s,lat=%s,lng=%s,diet=%s,allergens=%s,budget=%s
        WHERE id=%s RETURNING city,diet,allergens,budget
    """, (data.display_name, *values, uid)).fetchone()


@router.post("/api/profile")
def update_profile(data: Profile):
    """Start a new cart with the updated preferences, retaining the user's orders."""
    with database() as db:
        saved = save_profile(db, data)
        db.execute("DELETE FROM cart_items WHERE user_id=%s", (current_user.get()["id"],))
        return saved
