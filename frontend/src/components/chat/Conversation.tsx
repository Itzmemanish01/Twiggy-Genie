import { useEffect, useRef, useState } from "react";
import {
  ArrowUp, Check, ChevronRight, Clock3, Flame, LoaderCircle, MapPin, Minus,
  Plus, ShoppingBag, SlidersHorizontal, Sparkles, Trash2,
} from "lucide-react";
import { diets } from "../../features/profile/PreferencesForm";
import { chat, money, type Cart, type Dish, type Preferences, type Update } from "../../lib/genie";
import { Modal } from "../Modal";
import "./chat.css";

type Props = {
  profile: Preferences;
  token: string;
  onEdit: () => void;
  onAllergens: (allergens: string[]) => void;
};
type Turn = { prompt: string; tools: string[]; reply?: string; dishes?: Dish[] };

function DishOption({ dish, cart, busy, add }: {
  dish: Dish; cart: Cart; busy: boolean; add: () => void;
}) {
  const otherRestaurant = cart.items.length > 0 && cart.items[0].restaurant_id !== dish.restaurant_id;
  const count = cart.items.find(item => item.dish_id === dish.dish_id)?.quantity || 0;
  return <article className="dish">
    <small><Clock3 size={14}/>{dish.eta_minutes} min {dish.spice_level >= 4 && <><Flame size={14}/>Spicy</>}</small>
    <h3>{dish.name}</h3>
    <p>{dish.restaurant}</p>
    <p>{dish.veg_type === "veg" ? "Vegetarian" : dish.veg_type === "egg" ? "Egg" : "Non-veg"}
      {dish.allergens.length > 0 && " · Contains " + dish.allergens.join(", ").replaceAll("_", " ")}</p>
    <div className="dish-action">
      <strong>{money(dish.price)}</strong>
      <button disabled={busy || otherRestaurant} aria-label={"Add " + dish.name} onClick={add}>
        {count ? count + " in cart" : "Add"} <Plus size={16}/>
      </button>
    </div>
    {otherRestaurant && <small>Clear your cart to switch restaurants.</small>}
  </article>;
}

export function Conversation({ profile, token, onEdit, onAllergens }: Props) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [cart, setCart] = useState<Cart>({ items: [], total: 0 });
  const [preview, setPreview] = useState<string>();
  const [extra, setExtra] = useState(false);
  const [order, setOrder] = useState<string>();
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [notice, setNotice] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const count = cart.items.reduce((sum, dish) => sum + dish.quantity, 0);

  useEffect(() => {
    if (!turns.length || reviewing) return;
    end.current?.scrollIntoView({
      block: "end",
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }, [turns, reviewing, busy]);

  async function send(command: string, prompt = command) {
    if (busy || !command.trim()) return;
    setBusy(true);
    setNotice("");
    setPreview(undefined);
    setExtra(false);
    setTurns(previous => [...previous, { prompt, tools: [] }]);

    function updateTurn(data: Update) {
      setTurns(previous => {
        const turn = previous[previous.length - 1];
        return [...previous.slice(0, -1), {
          prompt: turn.prompt,
          tools: data.tool ? [...turn.tools, data.tool] : turn.tools,
          reply: data.reply ?? turn.reply,
          dishes: data.dishes,
        }];
      });
    }

    try {
      for await (const update of chat(token, command.trim(), preview, order)) {
        if (update.allergens) onAllergens(update.allergens);
        if (update.tool || update.reply) updateTurn(update);
        if (update.cart) {
          setCart(update.cart);
          if (!update.cart.items.length) setReviewing(false);
        }
        if (update.preview) {
          setPreview(update.preview);
          setExtra(!!update.extra);
          setReviewing(true);
        }
        if (update.order) {
          setOrder(update.order);
          setStatus("Placed");
        }
        if (["track", "cancel"].includes(command.trim().toLowerCase()) && update.reply &&
            ["Placed", "Accepted", "Preparing", "Out For Delivery", "Delivered", "Cancelled"].includes(update.reply)) {
          setStatus(update.reply);
        }
        if (reviewing && update.reply && !update.order && !update.preview && update.reply !== "Cart updated.") {
          setNotice(update.reply);
        }
      }
    } catch {
      const reply = "Connection lost. Check your cart before retrying.";
      updateTurn({ reply });
      setNotice(reply);
    } finally {
      setBusy(false);
    }
  }

  return <section className="conversation enter">
    <button className="preferences-link" disabled={busy} onClick={onEdit} aria-label="Edit preferences">
      <MapPin size={15}/>{profile.city} · {diets[profile.diet].label} · {money(profile.budget)}
      <SlidersHorizontal size={15}/>
    </button>
    {profile.allergens.length > 0 && <p className="exclusions" role="status">
      Excluding {profile.allergens.join(", ").replaceAll("_", " ")}
    </p>}
    {!turns.length && <div className="welcome">
      <img className="mascot" src="/genie.png" alt=""/>
      <h1>What are you <em>craving?</em></h1>
      <p className="subtitle">Tell me a dish, a budget or how soon you’d like to eat.</p>
      <div className="suggestions">
        {["Dosa under ₹400", "Something spicy in 30 min", "Biryani"].map(text =>
          <button key={text} onClick={() => send(text)}>{text}<ChevronRight size={16}/></button>)}
      </div>
    </div>}
    <div role="log" aria-label="Chat with Genie">
      {turns.map((turn, i) => <div className="turn" key={i}>
        <p className="request">{turn.prompt}</p>
        {turn.tools.length > 0 && <div className="trace" aria-label="Tool activity">
          <Sparkles size={14}/> {turn.tools.map(t => t.replaceAll("_", " ")).join(" → ")}
        </div>}
        {turn.reply && <p className="reply">{turn.reply}</p>}
        {!!turn.dishes?.length && <div className="results">
          {turn.dishes.filter(dish => !dish.allergens.some(tag => profile.allergens.includes(tag)))
            .map(dish => <DishOption key={dish.dish_id} dish={dish} busy={busy} cart={cart}
            add={() => send("Add " + dish.dish_id, "Add " + dish.name)} />)}
        </div>}
      </div>)}
      {busy && <LoaderCircle className="spin" size={20} aria-label="Waiting for Genie"/>}
    </div>
    {order && <section className="order panel">
      <strong><Check size={18}/>Order · {status}</strong>
      <small>{order}</small>
      {status !== "Cancelled" && status !== "Delivered" && <>
        <button className="text-button" disabled={busy} onClick={() => send("track", "Track order")}>Track order</button>
        {status !== "Out For Delivery" &&
          <button className="text-button" disabled={busy} onClick={() => send("cancel", "Cancel order")}>Cancel order</button>}
      </>}
    </section>}
    <div className="dock">
      {count > 0 && <button className="cart-bar" onClick={() => setReviewing(true)} disabled={busy}>
        <ShoppingBag size={18}/> View cart · {count} {count === 1 ? "item" : "items"} · {money(cart.total)}
        <ChevronRight size={18}/>
      </button>}
      <form className="composer" onSubmit={event => {
        event.preventDefault();
        if (!draft.trim() || busy) return;
        send(draft.trim());
        setDraft("");
      }}>
        <Sparkles size={20}/>
        <input aria-label="Message Genie" value={draft} onChange={e => setDraft(e.target.value)}
          placeholder="Ask Genie for a meal…" maxLength={500}/>
        <button aria-label="Send" disabled={busy || !draft.trim()}><ArrowUp size={22}/></button>
      </form>
    </div>
    <div ref={end}/>
    {reviewing && <Modal title={preview ? "Review your order" : "Your cart"} close={() => setReviewing(false)}>
      <p className="destination"><MapPin size={16}/>{cart.address || profile.city}</p>
      {cart.items.map(item => <div className="line-item" key={item.dish_id}>
        <strong>{item.name}</strong>
        <p>{item.restaurant} · {item.eta_minutes} min</p>
        <div className="quantity">
          <button aria-label={"Remove " + item.name} disabled={busy}
            onClick={() => send("Remove " + item.dish_id, "Remove " + item.name)}><Trash2 size={16}/></button>
          {cart.items.length === 1 && item.quantity > 1 &&
            <button aria-label="Decrease quantity" disabled={busy}
              onClick={() => send("Set " + (item.quantity - 1))}><Minus size={16}/></button>}
          {item.quantity} × {money(item.price)}
          <button aria-label={"Increase " + item.name} disabled={busy}
            onClick={() => send("Add " + item.dish_id, "Add another " + item.name)}><Plus size={16}/></button>
        </div>
      </div>)}
      <h3>Total · {money(cart.total)}</h3>
      {extra && <p>This total exceeds ₹2,000. Please confirm your spend again.</p>}
      {notice && <p role="alert">{notice}</p>}
      <button className="primary" disabled={busy}
        onClick={() => send(extra ? "yes again" : preview ? "yes" : "preview")}>
        {busy ? <LoaderCircle className="spin" size={20}/> :
          extra ? "Confirm " + money(cart.total) : preview ? "Yes, place order" : "Preview order"}
      </button>
      <button className="text-button" onClick={() => setReviewing(false)}>Back to chat</button>
    </Modal>}
  </section>;
}
