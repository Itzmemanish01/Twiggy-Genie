import { useCallback, useEffect, useState } from "react";
import { orderEvents, type Order } from "../lib/genie";

export function activeOrder(order: Order) {
  return order.status !== "DELIVERED" && order.status !== "CANCELLED";
}

export function useOrders(token: string) {
  const [orders, setOrders] = useState<Order[]>();
  const [clockOffset, setClockOffset] = useState(0);
  const [offline, setOffline] = useState(false);
  const [revision, setRevision] = useState(0);
  const refresh = useCallback(() => setRevision(n => n + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let retry: number;
    async function watch() {
      let complete = false;
      try {
        for await (const data of orderEvents(token, signal)) {
          if (signal.aborted) return;
          setOffline(false);
          setClockOffset(Date.parse(data.server_time) - Date.now());
          setOrders(data.orders);
          complete = !data.orders.some(activeOrder);
        }
      } catch {
        if (signal.aborted) return;
      }
      // The server closes the stream normally once there are no deliveries left.
      if (!complete && !signal.aborted) {
        setOffline(true);
        retry = window.setTimeout(watch, 4000);
      }
    }
    watch();
    const resume = () => { if (!document.hidden) refresh(); };
    document.addEventListener("visibilitychange", resume);
    return () => {
      document.removeEventListener("visibilitychange", resume);
      controller.abort();
      window.clearTimeout(retry);
    };
  }, [token, revision, refresh]);

  return { orders, clockOffset, offline, refresh };
}
