import { useState, type FormEvent } from "react";
import { ArrowRight, ChevronRight, Eye, EyeOff, KeyRound, Leaf, LoaderCircle, Mail, Sparkle, UserRound } from "lucide-react";
import { signIn, type Cart, type Preferences } from "../../lib/genie";
import { PreferencesForm } from "../profile/PreferencesForm";
import "./account.css";

type Props = {
  initial: Preferences;
  onStart: (profile: Preferences, token: string, chatFirst: boolean, cart?: Cart) => void;
};

export function AccountEntry({ initial, onStart }: Props) {
  const [signup, setSignup] = useState(false);
  const [step, setStep] = useState<"account" | "preferences" | "guest">("account");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [reveal, setReveal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function switchMode(create: boolean) {
    if (signup === create) return;
    setSignup(create);
    setPassword("");
    setRepeat("");
    setReveal(false);
    setError("");
  }

  function move(next: typeof step) {
    setStep(next);
    setError("");
    setReveal(false);
    window.scrollTo(0, 0);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (signup) {
      if (password !== repeat) return setError("The passwords don’t match. Please check both fields.");
      move("preferences");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const session = await signIn(email.trim(), password);
      onStart(session.profile, session.token, false, session.cart);
    } catch (err) {
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "Couldn’t reach Twiggy. Please try again.");
      setBusy(false);
    }
  }

  if (step !== "account") return <PreferencesForm initial={initial} onStart={onStart}
    signup={step === "preferences" ? { email: email.trim(), password, display_name: name.trim() } : undefined}
    onBack={() => move("account")}/>;

  return <section className="account-entry enter">
    <div className="genie-stage" aria-hidden="true">
      <Sparkle className="glint left" fill="currentColor" size={21}/>
      <Leaf className="glint right" size={24}/>
      <img src="/genie.png" alt=""/>
    </div>
    <div className="panel account-box">
      <div className="account-switch" data-signup={signup} role="group" aria-label="Account options">
        <button type="button" aria-pressed={!signup} onClick={() => switchMode(false)} disabled={busy}>Sign in</button>
        <button type="button" aria-pressed={signup} onClick={() => switchMode(true)} disabled={busy}>Sign up</button>
      </div>
      <form key={signup ? "signup" : "signin"} onSubmit={submit} className="account-form">
        <h1>{signup ? <>Join <em>Twiggy</em></> : <>Welcome <em>back!</em></>}</h1>
        <p>{signup ? "Step 1 of 2 · Create your sign-in details." : "Sign in to find your favourites and track orders."}</p>
        <fieldset disabled={busy}>
          {signup && <label className="account-field">Name
            <span><UserRound size={18}/><input autoComplete="name" placeholder="Your name" value={name}
              onChange={e => setName(e.target.value)} required maxLength={60} pattern=".*\S.*"/></span>
          </label>}
          <label className="account-field">Email address
            <span><Mail size={18}/><input type="email" autoComplete="username" required maxLength={254}
              placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)}/></span>
          </label>
          <div className="account-field">
            <label htmlFor="account-password">Password</label>
            <span><KeyRound size={18}/><input id="account-password" type={reveal ? "text" : "password"}
              autoComplete={signup ? "new-password" : "current-password"} required minLength={8} maxLength={256}
              placeholder={signup ? "At least 8 characters" : "Enter your password"}
              value={password} onChange={e => setPassword(e.target.value)}/>
              <button type="button" aria-label={reveal ? "Hide password" : "Show password"} onClick={() => setReveal(!reveal)}>
                {reveal ? <EyeOff size={18}/> : <Eye size={18}/>}
              </button>
            </span>
          </div>
          {signup && <label className="account-field">Confirm password
            <span><KeyRound size={18}/><input type={reveal ? "text" : "password"} autoComplete="new-password"
              required minLength={8} maxLength={256} placeholder="Repeat your password"
              value={repeat} onChange={e => setRepeat(e.target.value)}/></span>
          </label>}
          {error && <p role="alert">{error}</p>}
          <button type="submit" className="primary">
            {busy ? <>Signing in <LoaderCircle size={18} className="spin"/></> :
              <>{signup ? "Continue" : "Sign in"} <ArrowRight size={19}/></>}
          </button>
        </fieldset>
      </form>
      <div className="guest-link">
        <button disabled={busy} onClick={() => { setRepeat(""); setPassword(""); move("guest"); }}>
          Continue as guest <ChevronRight size={16}/>
        </button>
      </div>
    </div>
  </section>;
}
