import { useEffect, useState } from "react";
import { ArrowLeft, ChevronRight, Clock3, LoaderCircle, Search, Star } from "lucide-react";
import { browseDishes, money, type Cart, type Dish, type Preferences } from "../lib/genie";
import { DishOption } from "./DishOption";
import "./restaurants.css";

type Props = {
  token: string;
  profile: Preferences;
  busy: boolean;
  cart: Cart;
  add: (dish: Dish) => void;
};

const cuisines = ["South Indian", "North Indian", "Chinese", "Healthy", "Street Food", "Biryani", "Seafood", "Desserts"];

export function cuisinePhoto(dish: Dish, alternate: boolean) {
  // The image sheet has two rows of vegetarian dishes and two of non-veg/egg.
  let index = cuisines.indexOf(dish.cuisine);
  if (dish.veg_type === "nonveg") index += 8;
  if (dish.veg_type === "egg" && dish.cuisine !== "Desserts") {
    index = 15;
    alternate = dish.cuisine === "Biryani";
  }
  return {
    backgroundImage: alternate ? "url(/specials.webp)" : "url(/cuisines.webp)",
    backgroundPosition: (index % 4) * 100 / 3 + "% " + Math.floor(index / 4) * 100 / 3 + "%",
  };
}

function groupBy(dishes: Dish[], key: (dish: Dish) => string) {
  const groups = new Map<string, Dish[]>();
  for (const dish of dishes) {
    const id = key(dish);
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id)!.push(dish);
  }
  return [...groups.values()];
}

function dishesByName(menu: Dish[]) {
  return groupBy(menu, d => d.name.split(" (")[0])
    .map(variants => variants.sort((a, b) => a.price - b.price || a.eta_minutes - b.eta_minutes));
}

export function Restaurants({ token, profile, cart, busy, add }: Props) {
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState("");
  const [sort, setSort] = useState("recommended");
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setFailed(false);
    browseDishes(token, controller.signal).then(items => {
      setDishes(items);
      setLoading(false);
    }).catch(() => {
      if (!controller.signal.aborted) {
        setFailed(true);
        setLoading(false);
      }
    });
    return () => controller.abort();
  }, [token, attempt]);

  if (loading) return <p className="load-state" role="status"><LoaderCircle className="spin" size={20}/>Finding restaurants…</p>;
  if (failed) return <p className="load-state" role="alert">Couldn’t load menus.
    <button className="text-button" onClick={() => setAttempt(a => a + 1)}>Try again</button></p>;

  const available = dishes.filter(dish => !dish.allergens.some(tag => profile.allergens.includes(tag)));
  const menu = available.filter(dish => dish.restaurant_id === selected);
  const matches = available.filter(dish =>
    [dish.restaurant, dish.cuisine, dish.name].some(value => value.toLowerCase().includes(query.trim().toLowerCase())));
  const appearances = new Map<string, number>();
  const places = groupBy(matches, dish => dish.restaurant_id).map(items => {
    const place = items[0];
    const seen = appearances.get(place.cuisine) ?? 0;
    appearances.set(place.cuisine, seen + 1);
    return {
      place,
      photo: cuisinePhoto(place, seen % 2 === 1),
      price: Math.min(...items.map(item => item.price)),
      eta: Math.min(...items.map(item => item.eta_minutes)),
      count: dishesByName(items).length,
    };
  });
  if (sort === "rating") places.sort((a, b) => b.place.rating - a.place.rating);
  if (sort === "fastest") places.sort((a, b) => a.eta - b.eta);
  if (sort === "price") places.sort((a, b) => a.price - b.price);

  function selectRestaurant(id: string) {
    setSelected(id);
    window.scrollTo(0, 0);
  }

  if (menu.length) return <section className="discovery enter">
    <button className="text-button" onClick={() => selectRestaurant("")}><ArrowLeft size={16}/>All restaurants</button>
    <h1>{menu[0].restaurant}</h1>
    <p className="subtitle">{menu[0].cuisine} · {menu[0].rating} stars · {profile.city}</p>
    <div className="results">
      {dishesByName(menu).map(choices =>
        <DishOption key={choices[0].dish_id} choices={choices} cart={cart} busy={busy} add={add}/>)}
    </div>
  </section>;

  return <section className="discovery enter">
    <h1>Restaurants in <em>{profile.city}</em></h1>
    <div className="browse-controls">
      <label><Search size={19}/><input aria-label="Search restaurants, dishes or cuisines" type="search"
        placeholder="Restaurant, dish or cuisine" value={query} onChange={e => setQuery(e.target.value)}/></label>
      <select value={sort} aria-label="Sort restaurants" onChange={e => setSort(e.target.value)}>
        <option value="recommended">Recommended</option>
        <option value="rating">Top rated</option>
        <option value="fastest">Fastest delivery</option>
        <option value="price">Lowest price</option>
      </select>
    </div>
    {!places.length && <p className="load-state">
      {query ? <>No matches for “{query}”. <button className="text-button" onClick={() => setQuery("")}>Clear search</button></>
        : "No open restaurants fit these preferences. Try a different budget or city."}
    </p>}
    <div className="places">
      {places.map(({place, photo, price, eta, count}) =>
        <button className="place" key={place.restaurant_id} onClick={() => selectRestaurant(place.restaurant_id)}>
          <span className="cuisine-image" style={photo}>
            <span><Star size={13} fill="currentColor"/>{place.rating.toFixed(1)}</span>
          </span>
          <span className="place-info">
            <strong>{place.restaurant}</strong>
            <span>{place.cuisine} · {count} {count === 1 ? "dish" : "dishes"}</span>
            <span className="place-meta"><Clock3 size={15}/>{eta} min · From {money(price)} <ChevronRight size={16}/></span>
          </span>
        </button>)}
    </div>
  </section>;
}
