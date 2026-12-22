"""Resolve conversational references against the last displayed list or current cart."""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

NUMBERS = "zero one two three four five six seven eight nine ten".split()
ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
NUMBER = r"(?:\d{1,3}|" + "|".join(NUMBERS) + ")"
POSITION = re.compile(r"(?:the )?(?:(?:option|number|item|dish|choice) )?#?("
                      + "|".join(ORDINALS) + r"|last|\d{1,3})(?:st|nd|rd|th)?"
                      r"(?: (?:one|option|dish|item|choice))?(?: you (?:suggested|showed|recommended))?")
RELATIVE = re.compile(r"\b(less spicy|milder|cheaper|less expensive|more spicy|spicier|faster)\b")


class Action(BaseModel):
    """A proposal, never an MCP call. There is deliberately no place_order action."""
    model_config = ConfigDict(extra="forbid")
    action: Literal["add", "remove", "set", "swap", "view", "preview", "compare"]
    target: str = Field(default="", max_length=150, description="Dish name or position, e.g. second. No IDs.")
    quantity: int = Field(default=1, ge=1, le=100)
    replacement: str = Field(default="", max_length=150, description="Swap only, e.g. less spicy or masala dosa")


def number(word):
    return int(word) if word.isdecimal() else NUMBERS.index(word)


def clean(text):
    return re.sub(r"\s+", " ", text.casefold().strip(" .!?,"))


def parse(text, shown):
    """Fast paths for explicit commands. Free-form requests go to the model."""
    text = re.sub(r"^(?:(?:can|could|would) you |actually,? |please |kindly |i want to |i'd like to |i’d like to )+", "", clean(text))
    text = re.sub(r"(?: please|,? and (?:show|tell|give) me (?:the |my )?(?:total|price|bill|cart))$", "", text)
    if re.search(r"\b(?:don't|do not|never|instead of|if|unless|except|or)\b", text):
        return None
    if re.fullmatch(r"(?:(?:show|find|get|suggest)(?: me)? )?(?:something |anything |a |a similar )?(?:similar (?:but )?)?" + RELATIVE.pattern + r"(?: option| alternative| one| dish)?", text):
        return Action(action="compare", target="it", replacement=text)
    if re.fullmatch(r"(?:preview|check ?out|proceed to checkout|(?:place|review|preview|confirm|submit|finali[sz]e) (?:my |the |this )?order|order (?:it|now)|go to checkout)", text):
        return Action(action="preview")
    if re.fullmatch(r"(?:(?:show|view|open|check|see)(?: me)? |what(?:'s| is) (?:in )?)?(?:my |the )?(?:cart|basket|total|bill)(?: total)?", text):
        return Action(action="view")
    milder = re.fullmatch(r"make (it|that|this|that one) (?:a bit )?(less spicy|milder|cheaper|spicier)", text)
    if milder:
        return Action(action="swap", target=milder[1], replacement=milder[2])
    swap = re.fullmatch(r"(?:swap|replace|switch|change) (.+?) (?:for|with|to) (.+)", text)
    if swap and not re.fullmatch(NUMBER, swap[2]):
        return Action(action="swap", target=swap[1], replacement=swap[2]) if max(map(len, swap.groups())) <= 150 else None
    count = re.fullmatch(rf"(?:make|set|change|update) (.+?) (?:to )?({NUMBER})(?: (?:servings|portions|plates))?", text)
    if count and len(count[1]) <= 150 and 1 <= number(count[2]) <= 100:
        return Action(action="set", target=count[1], quantity=number(count[2]))
    remove = re.fullmatch(r"(?:remove|delete|drop|take out) (.+?)(?: from (?:my |the )?(?:cart|basket|order))?", text)
    if remove and len(remove[1]) <= 150:
        return Action(action="remove", target=remove[1])
    add = re.fullmatch(r"(?:add|put|include|get me|i'll take|i’ll take|i will take|i'll have|i’ll have|order|can i have|can i get) (.+?)(?: (?:to|in|into) (?:my |the )?(?:cart|basket|order))?", text)
    if add:
        target = add[1]
        if re.search(r"\b(?:under|below|within|something|anything|whatever|lunch|dinner|breakfast|meal|minutes?)\b", target):
            return None
        if target in {"another", "another one", "one more"}:
            return Action(action="add", target="another")
        amount = re.fullmatch(rf"({NUMBER}) (?:(?:plates?|servings?|portions?) of )?(.+)", target)
        qty = 1
        if amount:
            qty, target = number(amount[1]), amount[2]
        if 1 <= qty <= 100 and len(target) <= 150:
            return Action(action="add", target=target, quantity=qty)
    if shown and (POSITION.fullmatch(text) or text in {"the cheapest", "the fastest"}):
        return Action(action="add", target=text)
    return None


def resolve(target, rows, focus=None):
    """Return all plausible matches. A tied minimum is a question, not a guess."""
    target = clean(target)
    pos = POSITION.fullmatch(target)
    if pos:
        word = pos[1]
        index = len(rows) if word == "last" else int(word) if word.isdecimal() else ORDINALS.index(word) + 1
        return rows[index-1:index] if index > 0 else []
    target = re.sub(r"^(?:the|a|an) ", "", target)
    if target in {"it", "that", "this", "that one", "this one", "one", "another", "one more", "same", ""}:
        focused = [r for r in rows if r["dish_id"] == focus]
        return focused or rows
    rank = re.fullmatch(r"(cheapest|fastest|least expensive|quickest)(?: (?:one|option|dish|item))?", target)
    if rank and rows:
        key = "price" if rank[1] in {"cheapest", "least expensive"} else "eta_minutes"
        best = min(r[key] for r in rows)
        return [r for r in rows if r[key] == best]
    exact = [r for r in rows if target in (r["dish_id"].lower(), clean(r["name"]))]
    if exact:
        return exact
    words = set(re.findall(r"\w+", target))
    return [r for r in rows if words and words <= set(re.findall(r"\w+", clean(r["name"] + " " + r["restaurant"])))]


def alternatives(target, source, rows):
    """Compare actual catalogue fields, including strict inequalities for 'less'."""
    rows = [r for r in rows if r["dish_id"] != source["dish_id"]]
    relative = RELATIVE.findall(target)
    for comparison in relative:
        if comparison in {"less spicy", "milder"}:
            rows = [r for r in rows if r["spice_level"] < source["spice_level"]]
        elif comparison in {"more spicy", "spicier"}:
            rows = [r for r in rows if r["spice_level"] > source["spice_level"]]
        elif comparison == "faster":
            rows = [r for r in rows if r["eta_minutes"] < source["eta_minutes"]]
        else:
            rows = [r for r in rows if r["price"] < source["price"]]
    name = re.sub(r"\b(?:something|anything|similar|but|and|a|an|one|option|alternative|dish|bit)\b",
                  "", RELATIVE.sub("", target)).strip()
    return resolve(name, rows) if name else rows


def choice_label(index, row):
    return (f"{index}. {row['name']} · {row['restaurant']} · ₹{row['price']:g}"
            f" · Spice {row['spice_level']}/5")


def ask(context, action, rows, prompt):
    labels = [choice_label(i, row) for i, row in enumerate(rows[:6], 1)]
    context["_choice"] = {"action": action.model_dump(), "rows": rows[:6], "labels": labels}
    return {"reply": prompt, "choices": labels + ["Never mind"]}


def answer(text, choice):
    """Return a resolved action, or None for a new unrelated request."""
    reply = clean(text)
    rows = choice["rows"]
    labels = [clean(label) for label in choice["labels"]]
    if reply == "yes" and len(rows) == 1:
        matches = rows
    elif reply in labels:
        matches = [rows[labels.index(reply)]]
    else:
        matches = resolve(reply, rows)
    if len(matches) != 1:
        return None
    field = "replacement" if choice.get("swap") else "target"
    return Action(**choice["action"]).model_copy(update={field: matches[0]["dish_id"]})


async def execute(action, cart, context, session, budget, *, proposed=False):
    """Only resolve known dish IDs. MCP rechecks all invariants on each write."""
    items = cart["items"]
    shown = context.get("_shown", [])
    kind = action.action
    if kind == "view":
        contents = ", ".join(f"{r['quantity']} × {r['name']}" for r in items)
        yield {"reply": f"{contents}. Total ₹{cart['total']:g}." if items else "Your cart is empty."}
        return
    if kind == "compare":
        rows = items or shown
        matches = resolve(action.target, rows, context.get("_focus"))
        if not matches:
            yield {"reply": "Which dish should I compare against?"}
            return
        if len(matches) > 1:
            yield ask(context, action, matches, "Which dish should I compare against?")
            return
        source = matches[0]
        params = {k: v for k, v in context.items() if not k.startswith("_") and k not in {"query", "preferred_names"}}
        params.update(cuisine=source["cuisine"], limit=500)
        comparison = RELATIVE.search(clean(action.replacement))
        if not comparison:
            yield {"reply": "Would you like something cheaper, faster or milder?"}
            return
        if "spicy" in comparison[0] or comparison[0] in {"milder", "spicier"}:
            params.pop("min_spice", None)
            params.pop("max_spice", None)
        yield {"tool": "search_restaurants"}
        result = await session.call_tool("search_restaurants", params)
        if result.isError:
            yield {"reply": "I couldn’t check alternatives. Please try again."}
            return
        candidates = alternatives(comparison[0], source, result.structuredContent["dishes"])
        if not candidates:
            yield {"reply": f"No matching alternatives to {source['name']} in this cuisine. Your cart is unchanged."}
            return
        params.pop("limit")
        context.clear()
        context.update(params, _shown=candidates[:4])
        yield {"reply": f"Here are alternatives to {source['name']}. Which would you like?", "dishes": candidates[:4]}
        return
    if kind != "add" and not items:
        yield {"reply": "Your cart is empty. What would you like to add?"}
        return
    if kind == "preview":
        yield {"tool": "preview_order"}
        result = await session.call_tool("preview_order", {})
        if result.isError:
            yield {"reply": "I couldn’t preview this cart. Please check your items."}
            return
        data = result.structuredContent
        contents = ", ".join(f"{r['quantity']} × {r['name']}" for r in data["items"])
        yield {"cart": data, "preview": data["confirmation_id"],
               "reply": f"{contents}. Deliver to {data['address']} for ₹{data['total']:g}? Reply yes to order."}
        return

    adding = kind == "add"
    rows = shown if adding else items
    target = clean(action.target)
    direct = re.fullmatch(r"d\d{4}", target) and not proposed
    if adding and target in {"another", "one more", "another one"}:
        rows, target = items, "it"
    matches = resolve(target, rows, context.get("_focus"))
    if adding and not matches and not direct and not POSITION.fullmatch(target):
        query = re.sub(r"^(?:the|a|an|some) ", "", target)
        if query and query not in {"it", "this", "that", "that one", "this one"}:
            yield {"tool": "search_restaurants"}
            result = await session.call_tool("search_restaurants", {"query": query, "limit": 500})
            if not result.isError:
                matches = [r for r in result.structuredContent["dishes"]
                           if not items or r["restaurant_id"] == items[0]["restaurant_id"]]
            # Before adding an unseen dish, show the price and restaurant.
            proposed = True
    if not matches and not (direct and adding):
        if rows and POSITION.fullmatch(target):
            yield ask(context, action, rows, "That number isn’t on the list. Which dish did you mean?")
        else:
            yield {"reply": "I couldn’t match that dish. Which dish did you mean?"}
        return
    if len(matches) > 1 or proposed:
        verb = {"add": "add", "remove": "remove", "set": "update", "swap": "replace"}[kind]
        if len(matches) > 1:
            prompt = f"Which dish should I {verb}?"
        else:
            prompt = {"set": f"Change the quantity to {action.quantity}?",
                      "add": f"Add {action.quantity} × {matches[0]['name']} to your cart?",
                      "remove": f"Remove {matches[0]['name']} from your cart?",
                      "swap": f"Look for a replacement for {matches[0]['name']}?"}[kind]
        yield ask(context, action, matches, prompt)
        return

    dish_id = target.upper() if direct else matches[0]["dish_id"]
    tool = "add_to_cart" if adding else "edit_cart"
    args = {"dish_id": dish_id, "quantity": 0 if kind == "remove" else action.quantity}
    if kind == "swap":
        source = matches[0]
        yield {"tool": "get_menu"}
        menu = await session.call_tool("get_menu", {"restaurant_id": source["restaurant_id"]})
        remaining = budget - cart["total"] + source["price"] * source["quantity"]
        options = [] if menu.isError else [
            r for r in menu.structuredContent["dishes"]
            if r["is_open"] and r["price"] * source["quantity"] <= remaining
        ]
        wanted = clean(action.replacement)
        if POSITION.fullmatch(wanted):
            selected = resolve(wanted, shown)
            wanted = selected[0]["dish_id"].lower() if selected else "unavailable"
        candidates = alternatives(wanted, source, options)
        if not candidates:
            yield {"reply": "No matching replacement fits at this restaurant. Your cart is unchanged."}
            return
        if len(candidates) > 1 or RELATIVE.search(wanted) or not wanted:
            request = action.model_copy(update={"target": dish_id})
            question = ask(context, request, candidates, f"What should replace {source['name']} × {source['quantity']}?")
            context["_choice"]["swap"] = True
            yield question
            return
        args.update(replacement_id=candidates[0]["dish_id"], quantity=source["quantity"])
    yield {"tool": tool}
    result = await session.call_tool(tool, args)
    if result.isError:
        reason = result.content[0].text.lower()
        if "budget" in reason:
            yield {"reply": "That exceeds your budget."}
        elif "one restaurant" in reason:
            yield {"reply": "Choose an item from the same restaurant or clear your cart first."}
        else:
            yield {"reply": "I couldn't make that change. Check the dish, restaurant and quantity."}
        return
    updated = result.structuredContent
    focus = args.get("replacement_id", dish_id)
    context["_focus"] = focus if kind != "remove" else None
    if direct and kind != "swap":
        reply = "Cart updated."
    else:
        item = next((r for r in updated["items"] if r["dish_id"] == focus), None)
        summary = f"Removed {matches[0]['name']}" if not item else f"{item['quantity']} × {item['name']} in your cart"
        if kind == "swap":
            summary = f"Replaced {matches[0]['name']}. " + summary
        reply = f"{summary}. Total ₹{updated['total']:g}."
    yield {"cart": updated, "reply": reply}
