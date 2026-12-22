import { useState, useEffect } from "react";
import {
  Bike, Check, CheckCheck, ChefHat, ChevronDown, ChevronRight, CircleCheck, CircleX,
  Clock3, LoaderCircle, MapPin, ReceiptText, Store,
} from "lucide-react";
import { chat, money, type Order } from "../lib/genie";
import { activeOrder, type useOrders } from "../hooks/useOrders";
import { Modal } from "./Modal";
import { cuisinePhoto } from "./Restaurants";
import "./orders.css";

const stages = [
  { key: "PLACED", label: "Placed", icon: ReceiptText },
  { key: "ACCEPTED", label: "Accepted", icon: Store },
  { key: "PREPARING", label: "Preparing", icon: ChefHat },
  { key: "OUT_FOR_DELIVERY", label: "On the way", icon: Bike },
  { key: "DELIVERED", label: "Delivered", icon: CheckCheck },
];
const dateFormat = new Intl.DateTimeFormat("en-IN", {
  day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit",
});

function orderNumber(order: Order) {
  return "#" + order.order_id.slice(0, 8).toUpperCase();
}

function Countdown({ order, offset }: { order: Order; offset: number }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.ceil((Date.parse(order.delivery_at) - now - offset) / 1000));
  return <span className="countdown" role="timer">
    <Clock3 size={15}/>{seconds ? Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0") + " left"
      : "Updating…"}
  </span>;
}

function Progress({ order, offset }: { order: Order; offset: number }) {
  const current = stages.findIndex(stage => stage.key === order.status);
  return <div className="delivery-progress">
    <div className="delivery-heading">
      <strong role="status"><i/>{order.status === "OUT_FOR_DELIVERY" ? "Out for delivery" :
        ["Order placed", "Order accepted", "Preparing your food"][current]}</strong>
      <Countdown order={order} offset={offset}/>
    </div>
    <ol aria-label="Delivery progress">
      {stages.map(({ key, label, icon: Icon }, index) => <li key={key}
        className={index <= current ? "reached" : ""} aria-current={index === current ? "step" : undefined}>
        <span>{index < current ? <Check size={17}/> : <Icon size={17}/>}</span>
        {label}
      </li>)}
    </ol>
  </div>;
}

function Receipt({ order }: { order: Order }) {
  return <div className="receipt">
    {order.cart.items.map(dish => <div className="receipt-line" key={dish.dish_id}>
      <span>{dish.quantity} × {dish.name}</span>
      <strong>{money(dish.quantity * dish.price)}</strong>
    </div>)}
    <div className="receipt-line"><strong>Order total</strong><strong>{money(order.cart.total)}</strong></div>
    <p><MapPin size={15}/>{order.cart.address}</p>
    <small>Order ID · {order.order_id}</small>
  </div>;
}

type CardProps = { order: Order; offset: number; cancel: () => void; busy: boolean };

function OrderCard({ order, offset, cancel, busy }: CardProps) {
  const active = activeOrder(order);
  const first = order.cart.items[0];
  const quantity = order.cart.items.reduce((count, item) => count + item.quantity, 0);
  return <article className="panel order-card" aria-label={first.restaurant + " " + orderNumber(order)}>
    <div className="order-heading">
      <span className="order-photo" aria-hidden style={cuisinePhoto(first, false)}/>
      <div>
        <h3>{first.restaurant}</h3>
        <p><time dateTime={order.placed_at}>{dateFormat.format(Date.parse(order.placed_at))}</time> · {orderNumber(order)}</p>
      </div>
      {!active && (order.status === "DELIVERED"
        ? <span className="order-tag"><CircleCheck size={15}/>Delivered</span>
        : <span className="order-tag cancelled"><CircleX size={15}/>Cancelled</span>)}
    </div>
    {active && <Progress order={order} offset={offset}/>}
    <div className="order-summary">
      <span>{order.cart.items.map(dish => dish.quantity + " × " + dish.name).join(", ")}</span>
      <strong>{money(order.cart.total)}</strong>
    </div>
    <div className="order-actions">
      <details>
        <summary>View details · {quantity} {quantity === 1 ? "item" : "items"}<ChevronDown size={15}/></summary>
        <Receipt order={order}/>
      </details>
      {order.can_cancel && <button disabled={busy} onClick={cancel}>Cancel order</button>}
    </div>
  </article>;
}

type Props = ReturnType<typeof useOrders> & {
  token: string;
  busy: boolean;
  browse: () => void;
};

export function MyOrders({ orders, clockOffset, offline, refresh, token, busy, browse }: Props) {
  const [selected, setSelected] = useState<string>();
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState("");
  const target = orders?.find(order => order.order_id === selected);
  const active = orders?.filter(activeOrder) ?? [];
  const past = orders?.filter(order => !activeOrder(order)) ?? [];

  async function cancel(order: Order) {
    if (cancelling || !order.can_cancel) return;
    setCancelling(true);
    setError("");
    try {
      let confirmed = false;
      for await (const update of chat(token, "cancel", undefined, order.order_id)) {
        if (update.order_status === "CANCELLED") confirmed = true;
        else if (update.reply) setError(update.reply);
      }
      if (!confirmed) setError(message => message || "Couldn’t confirm cancellation. Check the order status.");
    } catch {
      setError("Connection lost. Check your order status before trying again.");
    } finally {
      setSelected(undefined);
      setCancelling(false);
      refresh();
    }
  }

  function card(order: Order) {
    return <OrderCard key={order.order_id} order={order} offset={clockOffset} busy={busy || cancelling}
      cancel={() => setSelected(order.order_id)}/>;
  }

  return <section className="orders enter" aria-label="My Orders">
    <h1>My <em>Orders</em></h1>
    {offline && <p className="order-error" role="alert">Reconnecting to live updates…
      <button className="text-button" onClick={refresh}>Retry</button></p>}
    {error && <p className="order-error" role="alert">{error}</p>}
    {!orders && !offline && <p className="load-state" role="status"><LoaderCircle size={19} className="spin"/>Loading orders…</p>}
    {orders?.length === 0 && !offline && <div className="empty-orders">
      <img className="mascot" src="/genie.png" alt=""/>
      <h2>No orders yet</h2>
      <p className="subtitle">Place your first order to follow it from the kitchen to your door.</p>
      <button className="primary" onClick={browse}>Browse restaurants<ChevronRight size={18}/></button>
    </div>}
    {active.length > 0 && <section>
      <div className="orders-title">
        <h2>In progress ({active.length})</h2>
        <span>4-minute delivery simulation</span>
      </div>
      {active.map(card)}
    </section>}
    {past.length > 0 && <section>
      <div className="orders-title"><h2>Past orders ({past.length})</h2></div>
      {past.map(card)}
    </section>}
    {target && <Modal title={target.can_cancel ? "Cancel this order?" : "Order updated"}
      close={() => { if (!cancelling) setSelected(undefined); }}>
      <p><strong>{target.cart.items[0].restaurant} · {money(target.cart.total)}</strong></p>
      <p className="cancel-message">{orderNumber(target)} · {target.cart.items.map(d => d.quantity + " × " + d.name).join(", ")}</p>
      {target.can_cancel ? <>
        <button className="primary" onClick={() => cancel(target)} disabled={cancelling}>
          {cancelling ? "Cancelling…" : "Yes, cancel order"}</button>
        <button className="text-button" disabled={cancelling} onClick={() => setSelected(undefined)}>Keep order</button>
      </> : <p>This order can no longer be cancelled.</p>}
    </Modal>}
  </section>;
}

export function ChatTracking({ orders, open }: { orders: Order[]; open: () => void }) {
  const active = orders.filter(activeOrder);
  const visible = active.length ? active : orders.slice(0, 1);
  return <aside className="chat-tracking" aria-live="polite">
    {visible.map(order => <button key={order.order_id} onClick={open}>
      <Bike size={18}/>
      <span>{order.cart.items[0].restaurant} {orderNumber(order)} · {stages.find(stage => stage.key === order.status)?.label ?? "Cancelled"}</span>
      <ChevronRight size={17}/>
    </button>)}
  </aside>;
}
