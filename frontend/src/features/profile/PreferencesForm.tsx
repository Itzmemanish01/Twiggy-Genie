import { useState, type FormEvent } from "react";
import {
  ArrowRight, Bean, Check, ChevronDown, Drumstick, Egg, EggFried, Leaf, Sparkles,
  LoaderCircle, MapPin, Milk, Minus, Nut, Plus, Shrimp, Sprout, Wheat,
} from "lucide-react";
import { startSession, type Preferences, type Registration } from "../../lib/genie";

const cities = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"];
export const diets = {
  veg: { label: "Vegetarian", icon: Leaf, color: "#3c9148" },
  nonveg: { label: "Non-veg", icon: Drumstick, color: "#ce5135" },
  eggetarian: { label: "Eggetarian", icon: EggFried, color: "#c1810c" },
  jain: { label: "Jain", icon: Sprout, color: "#247e6d" },
};
const allergens = {
  peanut: { label: "Peanuts", icon: Bean },
  dairy: { label: "Dairy", icon: Milk },
  gluten: { label: "Gluten", icon: Wheat },
  egg: { label: "Eggs", icon: Egg },
  tree_nut: { label: "Tree nuts", icon: Nut },
  shellfish: { label: "Shellfish", icon: Shrimp },
  soy: { label: "Soy", icon: Sprout },
};

type Props = {
  signup?: Registration;
  token?: string;
  initial: Preferences;
  onStart: (profile: Preferences, token: string, chatFirst: boolean) => void;
  onBack?: () => void;
};

export function PreferencesForm({ initial, token, onStart, onBack, signup }: Props) {
  const [address, setAddress] = useState(initial.address === initial.city ? "" : initial.address || "");
  const [name, setName] = useState(initial.display_name || "");
  const [city, setCity] = useState(initial.city);
  const [diet, setDiet] = useState(initial.diet);
  const [budget, setBudget] = useState(String(initial.budget));
  const [excluded, setExcluded] = useState(initial.allergens);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setBusy(true);
    const profile = { city, budget: Number(budget), diet, allergens: excluded,
      address: address.trim(), display_name: signup?.display_name || name.trim() || undefined };
    try {
      const chatFirst = (event.nativeEvent as SubmitEvent).submitter?.id === "start-chat";
      const session = await startSession(profile, token, signup);
      onStart({ ...profile, email: signup?.email || initial.email }, session, chatFirst);
    } catch (err) {
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "Couldn’t connect to Genie. Please retry.");
      setBusy(false);
    }
  }

  function adjust(amount: number) {
    setBudget(String(Math.min(10000000, Math.max(1, (Number(budget) || 0) + amount))));
  }

  return <section className="setup enter">
    <img className="mascot" src="/genie.png" alt="" />
    <h1>{token ? <>Update your <em>preferences</em></> : <>Let’s set your <em>table</em></>}</h1>
    <p className="subtitle">{token
      ? "Saving clears your cart and chat. Your orders stay in My Orders."
      : signup ? "Step 2 of 2 · Set up your delivery and food preferences." : "Guest orders are available in this tab until you sign out."}</p>
    <form className="panel preferences" onSubmit={submit}>
      <fieldset disabled={busy}>
        {initial.email && <label className="profile-input">Name
          <input autoComplete="name" value={name} onChange={e => setName(e.target.value)}
            required maxLength={60} pattern=".*\S.*" />
        </label>}
        <div className="profile-row">
          <label>Delivery city
            <span className="control city">
              <MapPin size={19} />
              <select value={city} onChange={e => { setCity(e.target.value); setAddress(""); }}>
                {cities.map(name => <option key={name}>{name}</option>)}
              </select>
              <ChevronDown size={17} />
            </span>
          </label>
          <div>
            <label htmlFor="budget">Order budget</label>
            <div className="control budget">
              <button type="button" aria-label="Decrease budget" onClick={() => adjust(-100)}
                disabled={Number(budget) <= 1}><Minus size={17}/></button>
              <label className="amount">
                <span aria-hidden>₹</span>
                <input id="budget" type="text" inputMode="numeric" required pattern="[1-9][0-9]{0,6}|10000000"
                  title="Enter a budget from ₹1 to ₹1,00,00,000" value={budget}
                  style={{ width: Math.max(1, budget.length) + "ch" }}
                  onFocus={event => event.target.select()}
                  onChange={event => setBudget(event.target.value.trim().replace(/^₹\s*/, ""))}
                />
              </label>
              <button type="button" aria-label="Increase budget" onClick={() => adjust(100)}
                disabled={Number(budget) >= 10000000}><Plus size={17}/></button>
            </div>
          </div>
        </div>
        <label className="profile-input">Delivery address {!(signup || initial.email) && "(optional)"}
          <input autoComplete="street-address" value={address} onChange={e => setAddress(e.target.value)}
            required={!!(signup || initial.email)} maxLength={300} pattern=".*\S.*"
            placeholder="Flat, street and locality"/>
        </label>
        <fieldset>
          <legend>Diet preference</legend>
          <div className="diet-options">
            {Object.entries(diets).map(([value, { label, icon: Icon, color }]) =>
              <label key={value} className="choice">
                <input type="radio" name="diet" value={value} checked={value === diet}
                  onChange={() => setDiet(value as Preferences["diet"])} />
                <Icon size={25} color={color} fill={color + "19"} />
                {label}
                {diet === value && <span className="tick"><Check size={11} strokeWidth={3.5}/></span>}
              </label>
            )}
          </div>
        </fieldset>
        <fieldset>
          <legend>Allergens to avoid <span>(optional)</span></legend>
          <div className="allergens">
            {Object.entries(allergens).map(([value, { label, icon: Icon }]) => {
              const selected = excluded.includes(value);
              return <button type="button" key={value} aria-pressed={selected}
                onClick={() => setExcluded(selected ? excluded.filter(item => item !== value) : [...excluded, value])}>
                {selected ? <Check size={16} strokeWidth={2.7}/> : <Icon size={16} />}
                {label}
              </button>;
            })}
          </div>
        </fieldset>
        {error && <p role="alert">{error}</p>}
        {signup ? <button className="primary" type="submit">
          {busy ? <LoaderCircle className="spin" size={20}/> : <>Create account <ArrowRight size={20}/></>}
        </button> : <div className="start-actions">
          <button className="primary" type="submit">
            {busy ? <>Connecting <LoaderCircle className="spin" size={20}/></> :
              <>Find restaurants <ArrowRight size={20}/></>}
          </button>
          <button id="start-chat" type="submit"><Sparkles size={18}/>Chat with Genie</button>
        </div>}
        {onBack && <button className="text-button" type="button" onClick={onBack}>
          {token ? "Keep current preferences" : signup ? "Back to account details" : "Back to sign in"}
        </button>}
      </fieldset>
    </form>
  </section>;
}
