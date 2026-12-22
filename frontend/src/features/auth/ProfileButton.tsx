import { useState } from "react";
import { ChevronDown, ChevronRight, LogOut, MapPin, ReceiptText, SlidersHorizontal, UserRound } from "lucide-react";
import { Modal } from "../../components/Modal";
import { money, signOut, type Preferences } from "../../lib/genie";
import { diets } from "../profile/PreferencesForm";

type Props = {
  profile: Preferences;
  token: string;
  edit: () => void;
  onSignOut: () => void;
};

export function ProfileButton({ profile, token, edit, onSignOut }: Props) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const name = profile.display_name || profile.email?.split("@")[0];
  const avatar = name ? name.slice(0, 1).toUpperCase() : <UserRound size={17}/>;

  async function logout() {
    setBusy(true);
    try {
      await signOut(token);
      onSignOut();
    } catch {
      setError("Couldn’t sign out. Check your connection and try again.");
      setBusy(false);
    }
  }

  return <>
    <button className="profile-button" aria-label="My profile" aria-haspopup="dialog" onClick={() => setOpen(true)}>
      <span className="avatar">{avatar}</span><span>Profile</span><ChevronDown size={15}/>
    </button>
    {open && <Modal title="My profile" close={() => { if (!busy) setOpen(false); }}>
      <section className="profile-summary">
        <div className="avatar">{avatar}</div>
        <h3>{name || "Guest"}</h3>
        <p>{profile.email || "This guest profile is temporary."}</p>
        <div className="saved-profile">
          <strong><MapPin size={15}/>{profile.address && profile.address !== profile.city ? profile.address + ", " : ""}{profile.city}</strong>
          <p>{diets[profile.diet].label} · {money(profile.budget)} per order</p>
          <p>{profile.allergens.length ? "Excluding " + profile.allergens.join(", ").replaceAll("_", " ") : "No allergens selected"}</p>
        </div>
        <button disabled={busy} onClick={() => { setOpen(false); edit(); }}>
          <SlidersHorizontal size={18}/>Edit profile & preferences<ChevronRight size={16}/>
        </button>
        <button disabled={busy} onClick={() => { setOpen(false); location.hash = "orders"; window.scrollTo(0, 0); }}>
          <ReceiptText size={18}/>My Orders<ChevronRight size={16}/>
        </button>
        {!profile.email && <p>Leaving guest mode ends access to these orders.</p>}
        {error && <p role="alert">{error}</p>}
        <button disabled={busy} onClick={logout}><LogOut size={18}/>{busy ? "Signing out…" : profile.email ? "Sign out" : "Leave guest mode"}</button>
      </section>
    </Modal>}
  </>;
}
