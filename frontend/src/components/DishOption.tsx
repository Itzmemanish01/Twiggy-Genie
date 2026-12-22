import { useState } from "react";
import { Clock3, Flame, Plus } from "lucide-react";
import { money, type Cart, type Dish } from "../lib/genie";

type Props = {
  choices: Dish[];
  cart: Cart;
  busy: boolean;
  add: (dish: Dish) => void;
  position?: number;
};

function variantLabel(name: string) {
  return name.match(/\((Regular|Large|Special|Combo)\)$/)?.[1] ?? "Original";
}

export function DishOption({ choices, cart, busy, add, position }: Props) {
  const [selection, setSelection] = useState("");
  const dish = choices.find(item => item.dish_id === selection) ?? choices[0];
  const otherRestaurant = cart.items.length > 0 && cart.items[0].restaurant_id !== dish.restaurant_id;
  const count = cart.items.find(item => item.dish_id === dish.dish_id)?.quantity || 0;
  const label = dish.veg_type === "veg" ? "Vegetarian" : dish.veg_type === "egg" ? "Egg" : "Non-veg";
  return <article className="dish">
    <small>{position && <b className="option-number" aria-label={"Option " + position}>{position}</b>}
      <Clock3 size={14}/>{dish.eta_minutes} min <Flame size={14}/>Spice {dish.spice_level}/5</small>
    <h3>{dish.name}</h3>
    <p>{dish.restaurant}</p>
    <span className={"diet-tag " + dish.veg_type}>{label}{dish.jain_friendly && " · Jain-friendly"}</span>
    {dish.allergens.length > 0 && <p>Contains {dish.allergens.join(", ").replaceAll("_", " ")}</p>}
    {choices.length > 1 && <select aria-label={"Choose a variant of " + dish.name.split(" (")[0]}
      value={dish.dish_id} onChange={event => setSelection(event.target.value)}>
      {choices.map(item => <option key={item.dish_id} value={item.dish_id}>
        {variantLabel(item.name)} · {money(item.price)} · Spice {item.spice_level}/5 · {item.eta_minutes} min
      </option>)}
    </select>}
    <div className="dish-action">
      <strong>{money(dish.price)}</strong>
      <button disabled={busy || otherRestaurant} aria-label={"Add " + dish.name} onClick={() => add(dish)}>
        {count ? count + " in cart" : "Add"} <Plus size={16}/>
      </button>
    </div>
    {otherRestaurant && <small>Clear your cart to switch restaurants.</small>}
  </article>;
}
