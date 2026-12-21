import json
import os
import re

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.agent.preferences import MORE_OPTIONS, extract_exclusions, previous_search, remember_search

router = APIRouter()
MEAL_WORDS = {"food", "meal", "meals", "breakfast", "lunch", "dinner", "brunch", "dish", "dishes"}


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    preview: str | None = None
    order: str | None = None


def event(**payload):
    return "data: " + json.dumps(payload) + "\n\n"


async def gemini_search(text, session, previous):
    from google import genai
    from google.genai import types

    tools = await session.list_tools()
    search = next(t for t in tools.tools if t.name == "search_restaurants")
    declaration = types.FunctionDeclaration(
        name=search.name, description=search.description, parameters_json_schema=search.inputSchema
    )
    async with genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"timeout": 15000}).aio as client:
        response = await client.models.generate_content(
            model=os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite",
            contents=json.dumps({"previous_search": previous, "request": text}),
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are Twiggy Genie. Call search_restaurants for meal requests including "
                    "requests with just a price or time constraint. For follow-ups reuse previous "
                    "filters unless changed. Use a short literal dish or restaurant substring for "
                    "query. Omit query for generic requests such as breakfast, lunch or dinner. "
                    "For South Indian breakfast use only cuisine='South Indian'. "
                    "Prices are whole rupees, so under 500 means max_price 499. For spicy use "
                    "min_spice 4. If ambiguous ask one concise food-related clarifying question. "
                    "Do not claim to have found dishes, changed carts or placed orders."
                ),
                tools=[types.Tool(function_declarations=[declaration])],
            ),
        )
    if not response.function_calls:
        question = (response.text or "").strip()
        return None, question if question.endswith("?") else "What dish or cuisine would you like?"
    params = {k: v for k, v in (response.function_calls[0].args or {}).items() if v is not None}
    # The catalogue has no meal-time labels. Only search names for specific foods.
    if str(params.get("query", "")).strip().casefold() in MEAL_WORDS:
        params.pop("query")
    if MORE_OPTIONS.search(text):
        params = {**previous, **params}
    return params, ""


def local_search(text):
    params = {}
    budget = re.search(r"(under|below|within)\s*(?:rs\.?|₹)?\s*(\d+(?:,\d+)*)(?!\d|,\d|\s*(?:min|hour))", text)
    minutes = re.search(r"(\d+)\s*min", text)
    if budget:
        params["max_price"] = int(budget[2].replace(",", "")) - int(budget[1] != "within")
    if minutes:
        params["max_eta"] = int(minutes[1])
    if "spicy" in text:
        params["min_spice"] = 4
    if "veg" in text and "non" not in text:
        params["veg"] = True
    for term in ("egg fried rice", "paneer biryani", "chicken biryani", "dosa", "biryani",
                 "paneer", "rice", "idli", "salad", "prawn", "chicken", "noodles"):
        if term in text:
            params["query"] = term
            break
    return params or None


async def respond(message, session, token):
    text = message.text.strip().lower()
    if text in {"exit", "quit", "bye"}:
        yield event(reply="I’ll pause here. You can return to your cart or start a new chat from preferences.")
        return
    if text in {"yes", "confirm", "yes again"} and message.preview:
        yield event(tool="place_order")
        result = await session.call_tool("place_order", {
            "confirmation_id": message.preview, "confirm_high_value": text == "yes again"
        })
        if result.isError:
            if "additional confirmation" in result.content[0].text:
                yield event(reply="This order exceeds ₹2,000. Reply “yes again” to approve the total.",
                            preview=message.preview, extra=True)
            else:
                yield event(reply="That preview is no longer valid. Request a new preview.")
            return
        order = result.structuredContent["order_id"]
        yield event(reply="Order placed. You can track or cancel it here.", order=order,
                    cart={"items": [], "total": 0})
        return
    if text in {"track", "cancel"} and message.order:
        tool = text + "_order"
        yield event(tool=tool)
        result = await session.call_tool(tool, {"order_id": message.order})
        yield event(reply="Order unavailable for this action." if result.isError else
                    result.structuredContent["status"].replace("_", " ").title())
        return

    declared, meal = extract_exclusions(text)
    if declared == []:
        yield event(reply="I couldn’t identify that allergy. I can filter peanuts, tree nuts, dairy, eggs, "
                    "gluten, soy and shellfish. Try “avoid peanuts” or select a filter in preferences.")
        return
    acknowledgement = ""
    if declared:
        yield event(tool="add_allergens")
        result = await session.call_tool("add_allergens", {"allergens": declared})
        if result.isError:
            yield event(reply="I couldn’t save the allergy filter. Please try again before ordering.")
            return
        data = result.structuredContent
        yield event(allergens=data["allergens"])
        labels = ", ".join(tag.replace("_", " ") for tag in data["allergens"])
        acknowledgement = f"I’m excluding dishes tagged with {labels}. "
        if data["removed"]:
            acknowledgement += "Removed from your cart: " + ", ".join(data["removed"]) + ". "
        yield event(reply=acknowledgement)

    yield event(tool="view_cart")
    cart = (await session.call_tool("view_cart", {})).structuredContent
    yield event(cart=cart)
    add = re.fullmatch(r"add (d\d{4})", text)
    edit = re.fullmatch(r"(?:make it|set) (two|one|\d+)", text)
    remove = re.fullmatch(r"remove (d\d{4})", text)
    if add:
        tool, args = "add_to_cart", {"dish_id": add[1].upper()}
    elif edit or remove:
        if edit and len(cart["items"]) != 1:
            yield event(reply="Which dish should I change?")
            return
        quantity = edit[1].replace("two", "2").replace("one", "1") if edit else "0"
        tool = "edit_cart"
        args = {"dish_id": remove[1].upper() if remove else cart["items"][0]["dish_id"],
                "quantity": int(quantity)}
    elif text == "preview":
        tool, args = "preview_order", {}
    else:
        previous = await run_in_threadpool(previous_search, token) or {}
        if declared:
            params = {**previous, **(local_search(meal) or {})}
        elif os.getenv("GEMINI_API_KEY"):
            from google.genai.errors import APIError

            try:
                params, question = await gemini_search(text, session, previous)
            except (APIError, httpx.HTTPError, TimeoutError):
                yield event(reply="Gemini is unavailable right now. Please retry your search shortly.")
                return
            if params is None:
                yield event(reply=question)
                return
            # Keep explicit numeric limits exact even when the model rounds them.
            limits = local_search(text) or {}
            for key in ("max_price", "max_eta"):
                if key in limits:
                    params[key] = limits[key]
        elif MORE_OPTIONS.search(text):
            params = {**previous, **(local_search(text) or {})}
        else:
            params = local_search(text)
        if params is None:
            yield event(reply="What dish or cuisine would you like?")
            return
        yield event(tool="search_restaurants")
        result = await session.call_tool("search_restaurants", params)
        if result.isError:
            yield event(reply=acknowledgement + "I couldn’t refresh the menu. Please try again.")
            return
        await run_in_threadpool(remember_search, token, params)
        dishes = result.structuredContent["dishes"][:4]
        question = "Which would you like?" if dishes else "No matches. What would you like to change?"
        yield event(reply=acknowledgement + question, dishes=dishes)
        return

    yield event(tool=tool)
    result = await session.call_tool(tool, args)
    if result.isError:
        reason = result.content[0].text
        yield event(reply="That exceeds your budget." if "budget" in reason else
                    "I couldn't make that change. Check the dish, restaurant and quantity.")
        return
    cart = result.structuredContent
    if tool == "preview_order":
        yield event(cart=cart, preview=cart["confirmation_id"],
                    reply=f"Deliver to {cart['address']} for ₹{cart['total']:g}? Reply yes to order.")
    else:
        yield event(cart=cart, reply="Cart updated.")


@router.post("/api/chat")
async def chat(message: Message, request: Request):
    headers = {"Authorization": request.headers["Authorization"]}
    url = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")

    async def stream():
        try:
            async with httpx.AsyncClient(headers=headers, timeout=30) as client:
                async with streamable_http_client(url, http_client=client) as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        async for chunk in respond(message, session, headers["Authorization"].split(" ", 1)[1]):
                            yield chunk
        except Exception:
            yield event(reply="Connection interrupted. Check your cart before retrying.")

    return StreamingResponse(stream(), media_type="text/event-stream")
