import { useState } from "react";
import { createRoot } from "react-dom/client";
import { ChefHat, CircleHelp } from "lucide-react";
import { PreferencesForm } from "./features/profile/PreferencesForm";
import { Conversation } from "./components/chat/Conversation";
import { Modal } from "./components/Modal";
import type { Preferences } from "./lib/genie";
import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/plus-jakarta-sans";
import "./style.css";

function App() {
  const [profile, setProfile] = useState<Preferences>({
    city: "Bengaluru", budget: 500, diet: "veg", allergens: [],
  });
  const [token, setToken] = useState("");
  const [editing, setEditing] = useState(false);
  const [help, setHelp] = useState(false);

  function start(preferences: Preferences, session: string) {
    setProfile(preferences);
    setToken(session);
    setEditing(false);
    window.scrollTo(0, 0);
  }

  return <>
    <header>
      <div className="brand">
        <span className="mark"><ChefHat size={25} /></span>
        <span>Twiggy <em>Genie</em></span>
      </div>
      <button className="help" onClick={() => setHelp(true)}>
        <CircleHelp size={17}/> How it works
      </button>
    </header>
    <main>
      {(!token || editing) && <PreferencesForm initial={profile} onStart={start}
        onBack={editing ? () => setEditing(false) : undefined} />}
      {token && <div hidden={editing}>
        <Conversation key={token} token={token} profile={profile}
          onAllergens={allergens => setProfile(previous => ({ ...previous, allergens }))}
          onEdit={() => {
            setEditing(true);
            window.scrollTo(0, 0);
          }}/>
      </div>}
    </main>
    {help && <Modal title="How it works" close={() => setHelp(false)}>
      <div className="instructions">
        <p>Choose your city, budget, diet and any allergens you want Genie to exclude.</p>
        <p>Ask for a dish, like “Dosa under ₹400”. Pick a result and add it to your cart. Each order comes from one restaurant.</p>
        <p>Review your cart before confirming. You can track or cancel your simulated order here.</p>
        <p>This demo uses a temporary profile. Refreshing the page starts a new session.</p>
      </div>
      <button className="primary" onClick={() => setHelp(false)}>Got it</button>
    </Modal>}
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
