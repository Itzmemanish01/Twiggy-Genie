import { useEffect, useRef, useState } from "react";
import {
  ArrowUp, ChevronRight, LoaderCircle, MapPin, Minus,
  Plus, ReceiptText, ShoppingBag, SlidersHorizontal, Sparkles, Store, Trash2,
} from "lucide-react";
import { diets } from "../../features/profile/PreferencesForm";
import { chat, money, type Cart, type Dish, type Preferences, type Update } from "../../lib/genie";
import { Modal } from "../Modal";
import { Restaurants } from "../Restaurants";
import { ChatTracking, MyOrders } from "../MyOrders";
import { activeOrder, useOrders } from "../../hooks/useOrders";
import { DishOption } from "../DishOption";
import "./chat.css";

type Props = {
  profile: Preferences;
  initialCart: Cart;
  token: string;
  onEdit: () => void;
  onProfile: (profile: Preferences) => void;
};
type Turn = { prompt: string; tools: string[]; reply?: string; dishes?: Dish[]; choices?: string[] };

type View = "chat" | "restaurants" | "orders";

function currentView(): View {
  return location.hash === "#orders" ? "orders" : location.hash === "#chat" ? "chat" : "restaurants";
}

export function Conversation({ profile, token, initialCart, onEdit, onProfile }: Props) {
  const [view, setView] = useState(currentView);
  const inChat = view === "chat";
  const [browsed, setBrowsed] = useState(view === "restaurants");
  const tracking = useOrders(token);
  const { orders, refresh } = tracking;
  const active = orders?.filter(activeOrder) ?? [];
  const [turns, setTurns] = useState<Turn[]>([]);
  const [cart, setCart] = useState<Cart>(initialCart);
  const [preview, setPreview] = useState<string>();
  const [extra, setExtra] = useState(false);
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [notice, setNotice] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const latestTurn = useRef<HTMLDivElement>(null);
  const count = cart.items.reduce((sum, dish) => sum + dish.quantity, 0);

  useEffect(() => {
    if (!inChat || !turns.length || reviewing) return;
    // On small screens the dish list can push the saved preferences above the viewport.
    const showReply = !!turns.at(-1)?.dishes?.length;
    (showReply ? latestTurn : end).current?.scrollIntoView({
      block: showReply ? "start" : "end",
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }, [turns, reviewing, busy, inChat]);

  useEffect(() => {
    function navigate() {
      const next = currentView();
      if (next === "restaurants") setBrowsed(true);
      if (next === "orders") refresh();
      setView(next);
      setNotice("");
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, [refresh]);

  function switchView(next: View) {
    location.hash = next;
  }

  function addDish(dish: Dish) {
    send("Add " + dish.dish_id, "Add " + dish.name);
  }

  async function send(command: string, prompt = command) {
    if (busy || !command.trim()) return;
    // Cancellation always goes through the selected receipt and its confirmation dialog.
    // A generic request must never silently cancel the newest of several orders.
    const request = command.trim().toLowerCase();
    if (/^(?:show (?:me )?)?my orders$|^cancel (?:my )?order$/.test(request)
        || (request === "cancel" && !turns.at(-1)?.choices)
        || (/^track(?: (?:my )?order)?$/.test(request) && active.length > 1)) {
      switchView("orders");
      return;
    }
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
          choices: data.choices,
        }];
      });
    }

    try {
      const latest = active[0] ?? orders?.[0];
      const action = /^track (?:my )?order$/.test(request) ? "track" : command.trim();
      for await (const update of chat(token, action, preview, action.toLowerCase() === "track" ? latest?.order_id : undefined)) {
        if (update.profile) {
          onProfile(update.profile);
          // Retain the conversation, retiring old menu cards and their Add buttons.
          setTurns(previous => previous.map(turn => turn.dishes ? { ...turn, dishes: undefined } : turn));
        } else if (update.allergens) {
          onProfile({ ...profile, allergens: update.allergens });
        }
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
          if (inChat) refresh();
          else switchView("orders");
        }
        if (update.order_status) refresh();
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
      <button aria-pressed={view === "restaurants"} onClick={() => switchView("restaurants")}><Store size={17}/>Restaurants</button>
      <button aria-pressed={inChat} onClick={() => switchView("chat")}><Sparkles size={17}/>Chat with Genie</button>
      <button aria-pressed={view === "orders"} onClick={() => switchView("orders")}>
        <ReceiptText size={17}/>My Orders
        {active.length > 0 && <span className="active-count" aria-hidden>{active.length}</span>}
      </button>
    </nav>
    {view !== "orders" && <button className="preferences-link" disabled={busy} onClick={onEdit} aria-label="Edit preferences">
      <MapPin size={15}/>{profile.city} · {diets[profile.diet].label} · {money(profile.budget)}
      <SlidersHorizontal size={15}/>
    </button>}
    {view !== "orders" && profile.allergens.length > 0 && <p className="exclusions" role="status">
      Excluding {profile.allergens.join(", ").replaceAll("_", " ")}
    </p>}
    {view === "orders" && <MyOrders {...tracking} token={token} busy={busy} browse={() => switchView("restaurants")}/>}
    {browsed && <div hidden={view !== "restaurants"}>
      <Restaurants key={[profile.city, profile.diet, profile.budget, ...profile.allergens].join("|")}
        token={token} profile={profile} cart={cart} busy={busy} add={addDish}/>
    </div>}
    {inChat && !turns.length && <div className="welcome">
      <img className="mascot" src="/genie.png" alt=""/>
      <h1>What are you <em>craving?</em></h1>
      <p className="subtitle">I’ll use your preferences. You can change them here anytime.</p>
      <div className="suggestions">
        {[profile.diet === "nonveg" ? "Chicken" : profile.diet === "eggetarian" ? "Egg fried rice" : "Dosa",
          "Something spicy in 30 min", "What’s available today?"].map(text =>
          <button key={text} onClick={() => send(text)}>{text}<ChevronRight size={16}/></button>)}
        <button onClick={() => send("Change my preferences")}><SlidersHorizontal size={15}/>Change my preferences</button>
      </div>
    </div>}
    <div role="log" aria-label="Chat with Genie" hidden={!inChat}>
      {turns.map((turn, i) => <div className="turn" key={i} ref={i === turns.length - 1 ? latestTurn : null}>
        <p className="request">{turn.prompt}</p>
        {turn.tools.length > 0 && <div className="trace" aria-label="Tool activity">
          <Sparkles size={14}/> {turn.tools.map(t => t.replaceAll("_", " ")).join(" → ")}
        </div>}
        {turn.reply && <p className="reply">{turn.reply}</p>}
        {i === turns.length - 1 && turn.choices && <div className="suggestions edit-choices">
          {turn.choices.map(choice => <button key={choice} disabled={busy}
            onClick={() => send(choice)}>{choice}</button>)}
        </div>}
        {!!turn.dishes?.length && <div className="results">
          {turn.dishes.filter(dish => !dish.allergens.some(tag => profile.allergens.includes(tag)))
            .map((dish, index) => <DishOption key={dish.dish_id} position={index + 1}
              choices={[dish]} busy={busy} cart={cart} add={addDish}/>)}
        </div>}
      </div>)}
      {busy && <LoaderCircle className="spin" size={20} aria-label="Waiting for Genie"/>}
    </div>
    {inChat && !!orders?.length && <ChatTracking orders={orders} open={() => switchView("orders")}/>}
    {view !== "orders" && <div className="dock">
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
          placeholder={turns.at(-1)?.choices ? "Pick one or reply…"
            : turns.at(-1)?.dishes?.length ? "Try “add the second one”…"
            : count ? "Try “checkout”…" : "Ask Genie for a meal…"} maxLength={500}/>
        <button aria-label="Send" disabled={busy || !draft.trim()}><ArrowUp size={22}/></button>
      </form>}
    </div>}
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
