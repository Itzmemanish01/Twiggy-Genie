"""Extract catalogue exclusions independently of the search model."""
import re
from hashlib import sha256

from psycopg.types.json import Jsonb

from app.core.accounts import database


TAGS = {
    "peanut": r"peanuts?|groundnuts?",
    "tree_nut": r"tree[ _-]?nuts?|almonds?|walnuts?|cashews?|pistachios?|hazelnuts?",
    "egg": r"eggs?",
    "dairy": r"dairy|milk|lactose",
    "gluten": r"gluten|wheat",
    "soy": r"soy(?:a|beans?)?",
    "shellfish": r"shellfish|shrimp|prawns?|crabs?|lobsters?",
}
FOOD = re.compile(r"\b(?:" + "|".join(TAGS.values()) + r"|nuts?)\b")
ALLERGY = r"\b(?:allerg(?:ic|ies|y|ens?)|intoleran(?:t|ce)|sensitive)\b"
FOOD_LIST = FOOD.pattern + r"(?:\s*(?:,|/|&|\band\b|\bor\b)\s*" + FOOD.pattern + r")*"
BEFORE = re.compile(
    rf"(?:{ALLERGY}|\b(?:avoid|without|excluding|exclude|no|skip|can't eat|cannot eat)\b)"
    rf"\s*[:\-]?\s*(?:(?:to|of|from|any|the|for|with)\s+)*({FOOD_LIST})"
)
AFTER = re.compile(rf"({FOOD_LIST})[ -]+(?:free\b|{ALLERGY})")
MORE_OPTIONS = re.compile(r"\b(?:options?|choices?|recommendations?|suggestions?|show me more|what else)\b")


def extract_exclusions(text):
    """Separate allergy declarations from the remaining meal request."""
    matches = [*BEFORE.finditer(text), *AFTER.finditer(text)]
    if not matches or re.search(r"\b(?:not|no longer) allergic|\bno allerg", text):
        return ([], text) if re.search(ALLERGY, text) else (None, text)
    result = set()
    for food in FOOD.findall(" ".join(match[1] for match in matches)):
        if food in {"nut", "nuts"}:
            result.update(("tree_nut", "peanut"))
        else:
            result.add(next(tag for tag, pattern in TAGS.items() if re.fullmatch(pattern, food)))
    meal = AFTER.sub(" ", BEFORE.sub(" ", text))
    return sorted(result), meal


def previous_search(token):
    with database() as db:
        row = db.execute("SELECT last_search FROM sessions WHERE digest=%s",
                         (sha256(token.encode()).hexdigest(),)).fetchone()
        return row["last_search"] if row else None


def remember_search(token, params):
    with database() as db:
        db.execute("UPDATE sessions SET last_search=%s WHERE digest=%s",
                   (Jsonb(params), sha256(token.encode()).hexdigest()))
