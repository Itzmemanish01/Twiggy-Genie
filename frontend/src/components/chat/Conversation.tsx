import { useEffect, useRef, useState } from "react";
import {
  ArrowUp, Check, ChevronRight, LoaderCircle, MapPin, Minus,
  Plus, ShoppingBag, SlidersHorizontal, Sparkles, Store, Trash2,
} from "lucide-react";
import { diets } from "../../features/profile/PreferencesForm";
import { chat, money, type Cart, type Dish, type Preferences, type Update } from "../../lib/genie";
import { Modal } from "../Modal";
import { Restaurants } from "../Restaurants";
import { DishOption } from "../DishOption";
import "./chat.css";

type Props = {
  profile: Preferences;
  chatFirst: boolean;
  token: string;
  onEdit: () => void;
  onAllergens: (allergens: string[]) => void;
};
type Turn = { prompt: string; tools: string[]; reply?: string; dishes?: Dish[] };

export function Conversation({ profile, token, chatFirst, onEdit, onAllergens }: Props) {
  const [inChat, setInChat] = useState(chatFirst);
  const [browsed, setBrowsed] = useState(!chatFirst);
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
    if (!inChat || !turns.length || reviewing) return;
    end.current?.scrollIntoView({
      block: "end",
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }, [turns, reviewing, busy, inChat]);

  function switchView(chat: boolean) {
    if (!chat) setBrowsed(true);
    setInChat(chat);
    setNotice("");
    window.scrollTo(0, 0);
  }

  function addDish(dish: Dish) {
    send("Add " + dish.dish_id, "Add " + dish.name);
  }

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
          setInChat(true);
        }
        if (["track", "cancel"].includes(command.trim().toLowerCase()) && update.reply &&
            ["Placed", "Accepted", "Preparing", "Out For Delivery", "Delivered", "Cancelled"].includes(update.reply)) {
          setStatus(update.reply);
        }
        if ((!inChat || reviewing) && update.reply && !update.order && !update.preview && update.reply !== "Cart updated.") {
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
    <nav className="mode-switch" aria-label="Ordering options">
      <button aria-pressed={!inChat} onClick={() => switchView(false)}><Store size={17}/>Restaurants</button>
      <button aria-pressed={inChat} onClick={() => switchView(true)}><Sparkles size={17}/>Chat with Genie</button>
    </nav>
    <button className="preferences-link" disabled={busy} onClick={onEdit} aria-label="Edit preferences">
      <MapPin size={15}/>{profile.city} · {diets[profile.diet].label} · {money(profile.budget)}
      <SlidersHorizontal size={15}/>
    </button>
    {profile.allergens.length > 0 && <p className="exclusions" role="status">
      Excluding {profile.allergens.join(", ").replaceAll("_", " ")}
    </p>}
    {browsed && <div hidden={inChat}>
      <Restaurants token={token} profile={profile} cart={cart} busy={busy} add={addDish}/>
    </div>}
    {inChat && !turns.length && <div className="welcome">
      <img className="mascot" src="/genie.png" alt=""/>
      <h1>What are you <em>craving?</em></h1>
      <p className="subtitle">Tell me a dish, a budget or how soon you’d like to eat.</p>
      <div className="suggestions">
        {[profile.diet === "nonveg" ? "Chicken" : profile.diet === "eggetarian" ? "Egg fried rice" : "Dosa",
          "Something spicy in 30 min", "What’s available today?"].map(text =>
          <button key={text} onClick={() => send(text)}>{text}<ChevronRight size={16}/></button>)}
      </div>
    </div>}
    <div role="log" aria-label="Chat with Genie" hidden={!inChat}>
      {turns.map((turn, i) => <div className="turn" key={i}>
        <p className="request">{turn.prompt}</p>
        {turn.tools.length > 0 && <div className="trace" aria-label="Tool activity">
          <Sparkles size={14}/> {turn.tools.map(t => t.replaceAll("_", " ")).join(" → ")}
        </div>}
        {turn.reply && <p className="reply">{turn.reply}</p>}
        {!!turn.dishes?.length && <div className="results">
          {turn.dishes.filter(dish => !dish.allergens.some(tag => profile.allergens.includes(tag)))
            .map(dish => <DishOption key={dish.dish_id} choices={[dish]} busy={busy} cart={cart} add={addDish}/>)}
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
      {!inChat && !reviewing && notice && <p className="cart-notice" role="status">{notice}</p>}
      {!inChat && busy && <LoaderCircle className="spin" size={20} aria-label="Updating cart"/>}
      {count > 0 && <button className="cart-bar" onClick={() => setReviewing(true)} disabled={busy}>
        <ShoppingBag size={18}/> View cart · {count} {count === 1 ? "item" : "items"} · {money(cart.total)}
        <ChevronRight size={18}/>
      </button>}
      {inChat && <form className="composer" onSubmit={event => {
        event.preventDefault();
        if (!draft.trim() || busy) return;
        send(draft.trim());
        setDraft("");
      }}>
        <Sparkles size={20}/>
        <input aria-label="Message Genie" value={draft} onChange={e => setDraft(e.target.value)}
          placeholder="Ask Genie for a meal…" maxLength={500}/>
        <button aria-label="Send" disabled={busy || !draft.trim()}><ArrowUp size={22}/></button>
      </form>}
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
          {item.quantity > 1 &&
            <button aria-label={"Decrease " + item.name} disabled={busy}
              onClick={() => send("Set " + item.dish_id + " " + (item.quantity - 1),
                "Change " + item.name + " to " + (item.quantity - 1))}><Minus size={16}/></button>}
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
      <button className="text-button" onClick={() => setReviewing(false)}>{inChat ? "Back to chat" : "Keep browsing"}</button>
    </Modal>}
  </section>;
}
