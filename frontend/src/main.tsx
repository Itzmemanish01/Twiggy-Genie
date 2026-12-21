import { useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const api = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
type Dish = {
  dish_id: string;
  name: string;
  price: number;
  quantity: number;
  restaurant: string;
  eta_minutes: number;
};
type Cart = { items: Dish[]; total: number };
type Update = {
  tool?: string;
  reply?: string;
  dishes?: Dish[];
  cart?: Cart;
  preview?: string;
  extra?: boolean;
  order?: string;
  user?: string;
};

function App() {
  const [token, setToken] = useState("");
  const [messages, setMessages] = useState<Update[]>([]);
  const [cart, setCart] = useState<Cart>({ items: [], total: 0 });
  const [preview, setPreview] = useState("");
  const [extra, setExtra] = useState(false);
  const [order, setOrder] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function signup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const response = await fetch(api + "/api/eval/token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...Object.fromEntries(form),
          allergens: String(form.get("allergens")).split(",").map(s => s.trim()).filter(Boolean),
        }),
      });
      if (!response.ok) throw Error();
      setToken((await response.json()).token);
    } catch {
      setError("Could not start a demo. Check your profile and API connection.");
    } finally {
      setBusy(false);
    }
  }

  async function send(text: string) {
    if (busy || !text.trim()) return;
    setBusy(true);
    setError("");
    setMessages(previous => [...previous, { user: text }]);
    setPreview("");
    setExtra(false);
    try {
      const response = await fetch(api + "/api/chat", {
        method: "POST",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify({ text, preview: preview || null, order: order || null }),
      });
      if (!response.ok || !response.body) throw Error();
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        const frames = (buffer + value).split("\n\n");
        buffer = frames.pop() || "";
        for (const frame of frames) {
          const update: Update = JSON.parse(frame.slice(6));
          if (update.cart) setCart(update.cart);
          if (update.preview) setPreview(update.preview);
          if (update.extra) setExtra(true);
          if (update.order) setOrder(update.order);
          if (update.tool || update.reply) setMessages(previous => [...previous, update]);
        }
      }
    } catch {
      setError("Connection lost. Check your cart before retrying.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <header>Twiggy <span>Genie</span></header>
    {!token ? <form className="profile" onSubmit={signup}>
      <h1>What’s for dinner?</h1>
      <p>Set up a temporary profile to try an order.</p>
      <label>City<select name="city">
        {["Bengaluru","Mumbai","Pune","Delhi","Hyderabad","Chennai"].map(c => <option key={c}>{c}</option>)}
      </select></label>
      <label>Diet<select name="diet">
        <option value="veg">Vegetarian</option><option value="jain">Jain</option>
        <option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option>
      </select></label>
      <label>Allergens, separated by commas<input name="allergens" placeholder="Peanut, dairy" /></label>
      <label>Budget in rupees<input name="budget" type="number" min="1" defaultValue="500" required /></label>
      <button disabled={busy}>Start demo</button>
    </form> : <main>
      <section>
        <h1>What are you craving?</h1>
        {!messages.length && <button onClick={() => send("Spicy vegetarian under ₹300 in 30 min")}>Spicy vegetarian under ₹300 in 30 min</button>}
        {messages.map((m, index) => <div key={index}>
          {m.user && <p className="user">{m.user}</p>}
          {m.tool && <small>Calling {m.tool.replaceAll("_"," ")}</small>}
          {m.reply && <p>{m.reply}</p>}
          {m.dishes?.map(d => <button className="dish" disabled={busy} key={d.dish_id} onClick={() => send("Add " + d.dish_id)}>
            <strong>{d.name} · ₹{d.price}</strong>
            <span>{d.restaurant} · {d.eta_minutes} min · Add +</span>
          </button>)}
        </div>)}
        <form className="composer" onSubmit={e => {
          e.preventDefault();
          const form = e.currentTarget;
          send(String(new FormData(form).get("message")));
          form.reset();
        }}>
          <input name="message" aria-label="Message Genie" placeholder="Try dosa under ₹400" required maxLength={500}/>
          <button disabled={busy}>{busy ? "…" : "Send"}</button>
        </form>
      </section>
      <aside><h2>Your cart</h2>
        {!cart.items.length && <p>Your cart is empty.</p>}
        {cart.items.map(d => <p key={d.dish_id}>{d.quantity} × {d.name} · ₹{d.price*d.quantity}
          <button className="link" disabled={busy} onClick={() => send("Remove " + d.dish_id)}>Remove</button></p>)}
        <h3>Total · ₹{cart.total}</h3>
        {!!cart.items.length && <button disabled={busy} onClick={() => send(extra ? "yes again" : preview ? "yes" : "preview")}>
          {extra ? "Confirm high total" : preview ? "Yes, place order" : "Preview order"}</button>}
        {order && <div><p>Order {order}</p>
          <button disabled={busy} onClick={() => send("track")}>Track</button>
          <button className="link" disabled={busy} onClick={() => send("cancel")}>Cancel</button></div>}
      </aside>
    </main>}
    {error && <p role="alert">{error}</p>}
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
