const api = (import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "")).replace(/\/$/, "");

export type Preferences = {
  display_name?: string | null;
  address?: string;
  email?: string | null;
  city: string;
  budget: number;
  diet: "veg" | "eggetarian" | "jain" | "nonveg";
  allergens: string[];
};

export type Dish = {
  dish_id: string;
  name: string;
  price: number;
  quantity: number;
  restaurant: string;
  restaurant_id: string;
  cuisine: string;
  rating: number;
  jain_friendly: boolean;
  eta_minutes: number;
  veg_type: string;
  allergens: string[];
  spice_level: number;
};

export type Cart = { items: Dish[]; total: number; address?: string };
export type Order = {
  order_id: string;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  placed_at: string;
  delivery_at: string;
  can_cancel: boolean;
  cart: Cart;
};
type History = { server_time: string; orders: Order[] };
export type Update = {
  profile?: Preferences;
  choices?: string[];
  allergens?: string[];
  tool?: string;
  reply?: string;
  dishes?: Dish[];
  cart?: Cart;
  preview?: string;
  extra?: boolean;
  order?: string;
  order_status?: Order["status"];
};

export const money = (amount: number) => "₹" + amount.toLocaleString("en-IN");

export async function browseDishes(token: string, signal: AbortSignal): Promise<Dish[]> {
  // The v1 catalogue has 20 restaurants per city with 25 dishes each.
  const response = await fetch(api + "/api/search_restaurants?limit=500", {
    method: "POST",
    headers: { Authorization: "Bearer " + token },
    signal,
  });
  if (!response.ok) throw Error("Could not load menus");
  return (await response.json()).dishes;
}

export type Registration = { email: string; password: string; display_name: string };

export async function startSession(profile: Preferences, token?: string, signup?: Registration): Promise<string> {
  const response = await fetch(api + (token ? "/api/profile" : signup ? "/api/signup" : "/api/eval/token"), {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token && { Authorization: "Bearer " + token }) },
    body: JSON.stringify({ ...profile, ...signup }),
  });
  if (response.status === 409) throw Error("That email is registered. Go back and sign in instead.");
  if (response.status === 422) throw Error("Please check your address, email and preferences.");
  if (!response.ok) throw Error("Couldn’t save your preferences. Please try again.");
  return token || (await response.json()).token;
}

export async function signIn(email: string, password: string) {
  const response = await fetch(api + "/api/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (response.status === 401 || response.status === 422) throw Error("Check your email and password and try again.");
  if (!response.ok) throw Error("Sign-in is unavailable. Please try again.");
  const { token } = await response.json();
  const data = await restoreSession(token);
  if (!data) throw Error("Session expired. Please sign in again.");
  return { token, ...data };
}

export async function signOut(token: string) {
  const response = await fetch(api + "/api/logout", {
    method: "POST", headers: { Authorization: "Bearer " + token },
  });
  if (!response.ok && response.status !== 401) throw Error("Sign-out failed");
}

export async function restoreSession(token: string, signal?: AbortSignal) {
  const options = { headers: { Authorization: "Bearer " + token }, signal };
  const profile = await fetch(api + "/api/profile", options);
  if (profile.status === 401) return null;
  if (!profile.ok) throw Error("Profile unavailable");
  const cart = await fetch(api + "/api/view_cart", { ...options, method: "POST" });
  if (!cart.ok) throw Error("Cart unavailable");
  return { profile: await profile.json() as Preferences, cart: await cart.json() as Cart };
}

export async function* orderEvents(token: string, signal: AbortSignal) {
  const response = await fetch(api + "/api/orders/events", {
    headers: { Authorization: "Bearer " + token }, signal,
  });
  yield* readEvents<History>(response);
}

export async function* chat(token: string, text: string, preview?: string, order?: string) {
  const response = await fetch(api + "/api/chat", {
    method: "POST",
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: JSON.stringify({ text, preview, order }),
  });
  yield* readEvents<Update>(response);
}

async function* readEvents<T>(response: Response) {
  if (!response.ok || !response.body) throw Error("Stream unavailable");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    const frames = (buffer + value).split("\n\n");
    buffer = frames.pop() || "";
    for (const frame of frames) {
      if (frame.startsWith("data: ")) yield JSON.parse(frame.slice(6)) as T;
    }
  }
}
