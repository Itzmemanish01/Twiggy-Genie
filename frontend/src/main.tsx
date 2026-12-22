import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ChefHat, CircleHelp, LoaderCircle } from "lucide-react";
import { PreferencesForm } from "./features/profile/PreferencesForm";
import { AccountEntry } from "./features/auth/AccountEntry";
import { ProfileButton } from "./features/auth/ProfileButton";
import { Conversation } from "./components/chat/Conversation";
import { Modal } from "./components/Modal";
import { restoreSession, type Cart, type Preferences } from "./lib/genie";
import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/plus-jakarta-sans";
import "./style.css";

const sessionKey = "twiggy.demo";
const defaults: Preferences = { city: "Bengaluru", budget: 500, diet: "veg", allergens: [] };

function App() {
  const [profile, setProfile] = useState<Preferences>(defaults);
  const [token, setToken] = useState("");
  const [restoring, setRestoring] = useState(() => !!sessionStorage.getItem(sessionKey));
  const [failed, setFailed] = useState(false);
  const [initialCart, setInitialCart] = useState<Cart>({ items: [], total: 0 });
  const [revision, setRevision] = useState(0);
  const [editing, setEditing] = useState(false);
  const [help, setHelp] = useState(false);

  useEffect(() => {
    const saved = sessionStorage.getItem(sessionKey);
    if (!saved) return;
    const controller = new AbortController();
    restoreSession(saved, controller.signal).then(data => {
      if (data) {
        setProfile(data.profile);
        setInitialCart(data.cart);
        setToken(saved);
      } else {
        sessionStorage.removeItem(sessionKey);
      }
      setRestoring(false);
    }).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, []);

  function start(preferences: Preferences, session: string, openChat: boolean, cart: Cart = { items: [], total: 0 }) {
    sessionStorage.setItem(sessionKey, session);
    history.replaceState(null, "", openChat ? "#chat" : "#restaurants");
    setInitialCart(cart);
    setRevision(value => value + 1);
    setProfile(preferences);
    setToken(session);
    setEditing(false);
    window.scrollTo(0, 0);
  }

  function editProfile() {
    setEditing(true);
    window.scrollTo(0, 0);
  }

  function signedOut() {
    sessionStorage.removeItem(sessionKey);
    history.replaceState(null, "", location.pathname);
    setProfile(defaults);
    setToken("");
    setInitialCart({ items: [], total: 0 });
    setEditing(false);
    window.scrollTo(0, 0);
  }

  return <>
    <header>
      <div className="brand">
        <span className="mark"><ChefHat size={25} /></span>
        <span>Twiggy <em>Genie</em></span>
      </div>
      <div className="header-actions">
        <button className="help" aria-label="How it works" onClick={() => setHelp(true)}>
          <CircleHelp size={17}/> <span>How it works</span>
        </button>
        {token && !editing && <ProfileButton profile={profile} token={token} edit={editProfile} onSignOut={signedOut}/>}
      </div>
    </header>
    <main>
      {restoring && (failed ? <p className="load-state" role="alert">Couldn’t load your session.
        <button className="text-button" onClick={() => location.reload()}>Try again</button>
      </p> : <p className="load-state" role="status"><LoaderCircle className="spin" size={20}/>Loading your table…</p>)}
      {!restoring && !token && <AccountEntry initial={defaults} onStart={start}/>}
      {editing && token && <PreferencesForm initial={profile} token={token} onStart={start}
        onBack={() => setEditing(false)} />}
      {token && <div hidden={editing}>
        <Conversation key={revision} token={token} profile={profile} initialCart={initialCart}
          onProfile={next => setProfile(old => ({ ...old, ...next,
            address: next.address ?? (next.city === old.city ? old.address : next.city) }))}
          onEdit={editProfile}/>
      </div>}
    </main>
    {help && <Modal title="How it works" close={() => setHelp(false)}>
      <div className="instructions">
        <p>Choose your city, budget, diet and any allergens you want Genie to exclude.</p>
        <p>Say “Change my diet to Jain” or “Set my budget to ₹800” to save new defaults. “Something under ₹300” filters a search and leaves your saved budget unchanged.</p>
        <p>Browse matching restaurants or ask Genie for a meal. Both views share a cart, with one restaurant per order.</p>
        <p>Open My Orders for live delivery updates and receipts. You can cancel before dispatch.</p>
        <p>Demo deliveries take four minutes. Menu times show the full preparation and travel estimate.</p>
        <p>Sign in to return to your saved preferences, cart and orders. Guest access ends when you leave guest mode or close this tab.</p>
      </div>
      <button className="primary" onClick={() => setHelp(false)}>Got it</button>
    </Modal>}
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
