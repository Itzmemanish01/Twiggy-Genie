"""Recognise explicit edits to saved defaults separately from meal search filters."""
import re
from dataclasses import dataclass, field

from app.agent.preferences import extract_exclusions

DIETS = {"veg": "Vegetarian", "nonveg": "Non-veg", "jain": "Jain", "eggetarian": "Eggetarian"}
CITIES = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"]
QUESTIONS = {
    "profile": ("What would you like to change?", ["Diet", "Budget", "City", "Allergens"]),
    "diet": ("Which diet should I save?", list(DIETS.values())),
    "city": ("Which city should I deliver to?", CITIES),
    "budget": ("What should your order budget be in whole rupees?", ["₹300", "₹500", "₹800", "₹1,000"]),
    "exclude": ("Which allergens should I add to your exclusions?",
                ["Peanuts", "Tree nuts", "Dairy", "Eggs", "Gluten", "Soy", "Shellfish"]),
}

FIELD = re.compile(
    r"(?:(?P<diet>diet(?:ary)?(?: preferences?)?|food preferences?)|"
    r"(?P<budget>(?:order |default )?budget|spending limit)|"
    r"(?P<city>(?:delivery )?(?:city|location))|"
    r"(?P<exclude>allerg(?:ies|y|ens?)|exclusions?)|(?P<profile>preferences?|profile|settings)"
    r")\b"
)
DIET = re.compile(r"(non[ -]?veg(?:etarian)?|veg(?:etarian)?|jain|egg?etarian)(?: diet)?")
AMOUNT = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d+|\d{1,3}(?:,\d{2})*,\d{3})\s*(?:rupees|rs\.?|inr)?")
INTRO = re.compile(
    r"^(?:(?:hey genie|genie|hey|please|(?:can|could|would) (?:you|u)|can i|"
    r"i (?:want|need|would like) to|i'd like to|let me)[, ]+)*"
)
ACTION = re.compile(r"^(?:change|update|set|switch|edit|save|make|raise|lower|increase|decrease|reduce)\b\s*")
CONNECTOR = re.compile(r"^(?:from .+? to |(?:to be|to|as|is|are|at|for)\b|[:=])\s*")


@dataclass
class Edit:
    changes: dict = field(default_factory=dict)
    ask: str | None = None
    reply: str = ""


def parse_value(value, key):
    """Only accept complete values. A dish name or a delivery time is never a budget."""
    if key in (None, "diet"):
        match = DIET.fullmatch(value)
        if match:
            diet = match[1].replace("-", "").replace(" ", "").replace("vegetarian", "veg")
            return {"diet": "eggetarian" if diet == "egetarian" else diet}
    if key in (None, "city"):
        city = {"bangalore": "Bengaluru", "new delhi": "Delhi", "bombay": "Mumbai"}.get(value, value.title())
        if city in CITIES:
            return {"city": city}
    if key == "budget":
        match = AMOUNT.fullmatch(value)
        if match:
            amount = int(match[1].replace(",", ""))
            if 0 < amount <= 10_000_000:
                return {"budget": amount}
    if key == "exclude":
        tags, rest = extract_exclusions("avoid " + value)
        if tags and not rest.strip(" ,"):
            return {"exclude": tags}
    return {}


def profile_edit(text, pending=None, budget=None):
    """A missing value is resolved only by a matching follow-up in this session."""
    text = " ".join(text.replace("’", "'").lower().split()).strip(" .!?")
    text = re.sub(r"[, ]+please$", "", INTRO.sub("", text))
    if pending and text in {"never mind", "nevermind", "skip", "stop", "cancel"}:
        return Edit(reply="I’ve kept your current preferences.")
    if re.search(r"\b(?:don't|dont|do not|never|not|if|instead of)\b", text):
        return None
    if re.match(r"(?:remove|clear|delete|reset)\b.*\b(?:allerg\w*|exclusions?)\b", text):
        return Edit(reply="Use Edit preferences to review and remove an allergy. I’ve kept all exclusions in place.")

    # An edit needs an explicit instruction, a profile statement, or a direct
    # answer to a question. "Show non-veg under 400" remains a meal search.
    addition = re.fullmatch(r"add (.+) to (?:my )?(?:allergies|allergens|exclusions)", text)
    if addition:
        tags = parse_value(addition[1], "exclude")
        return Edit(tags) if tags else Edit(ask="exclude")
    verb = ACTION.match(text)
    statement = re.match(r"^(?:i am|i'm|im|i prefer|i have switched to|i switched to) (?:a |in |an )?", text)
    if statement:
        value = re.sub(r" now$", "", text[statement.end():])
        changes = parse_value(value, None)
        return Edit(changes) if changes else None
    if pending and pending != "profile" and not verb:
        answer = parse_value(CONNECTOR.sub("", text), pending)
        if answer:
            return Edit(answer)
        if pending == "budget" and re.fullmatch(r"[-+₹.,\d ]+", text):
            return Edit(ask="budget", reply="Enter a whole amount from ₹1 to ₹1,00,00,000. ")

    body = text[verb.end():] if verb else text
    body = re.sub(r"^(?:i want |i'd like )?(?:my |the )?(?:new )?", "", body)
    if not verb and not pending and not re.match(r"^(?:my |i want my |i'd like my )", text):
        if not re.match(r"^(?:diet|budget|city|location)(?: preference)?\s*(?:is\b|[:=])", body):
            return None
    if re.search(r"\bor\b", body) and FIELD.match(body):
        return Edit(ask="profile")
    body = re.sub(r"^(?:me |it )?to ", "", body)
    # Split on a second field, keeping lists such as "peanuts and soy" intact.
    parts = re.split(r"(?:,\s*|\s+and\s+)(?=(?:(?:set|change|update) )?(?:my )?(?:"
                     r"diet|budget|city|location|allerg|delivery|order budget))", body)
    changes = {}
    for part in parts:
        part = re.sub(r"^(?:(?:set|change|update) )?(?:my )?", "", part)
        match = FIELD.match(part)
        key = match.lastgroup if match else None
        if not match and not verb and pending != "profile":
            return None
        value = CONNECTOR.sub("", part[match.end():].strip() if match else part)
        value = re.sub(r"^now | now$", "", value)
        if key == "profile" and value:
            key = "diet" if DIET.fullmatch(value) else "profile"
        if key == "budget" and value.startswith("by ") and verb and budget is not None:
            amount = AMOUNT.fullmatch(value[3:])
            action = verb[0].strip()
            if amount and action in {"raise", "increase", "lower", "decrease", "reduce"}:
                delta = int(amount[1].replace(",", ""))
                value = str(budget + (delta if action in {"raise", "increase"} else -delta))
        parsed = parse_value(value, key)
        if not parsed:
            if key:
                if len(parts) > 1:
                    return Edit(ask="profile", reply="Let’s change one preference at a time. ")
                return Edit(ask=key)
            return None
        changes.update(parsed)
    return Edit(changes)
