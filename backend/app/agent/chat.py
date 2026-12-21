import json
import os
import re

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field

router = APIRouter()


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    preview: str | None = None
    order: str | None = None


def event(**payload):
    return "data: " + json.dumps(payload) + "\n\n"


async def search_parameters(text, session):
    if os.getenv("GEMINI_API_KEY"):
        from google import genai
        from google.genai import types

        tools = await session.list_tools()
        search = next(t for t in tools.tools if t.name == "search_restaurants")
        declaration = types.FunctionDeclaration(
            name=search.name, description=search.description, parameters_json_schema=search.inputSchema
        )
        async with genai.Client().aio as client:
            response = await client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                contents=text,
                config=types.GenerateContentConfig(
                    system_instruction="Use search_restaurants for a clear meal search. Use a short dish substring as query. For spicy use min_spice 4. If ambiguous, ask one question.",
                    tools=[types.Tool(function_declarations=[declaration])],
                ),
            )
        if not response.function_calls:
            return None
        return response.function_calls[0].args or {}

    params = {}
    budget = re.search(r"(under|below|within)\s*(?:rs\.?|₹)?\s*(\d+)(?!\d|\s*min)", text)
    minutes = re.search(r"(\d+)\s*min", text)
    if budget:
        params["max_price"] = int(budget[2]) - int(budget[1] != "within")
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


async def respond(message, session):
    text = message.text.strip().lower()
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
        params = await search_parameters(text, session)
        if params is None:
            yield event(reply="What dish or cuisine would you like?")
            return
        yield event(tool="search_restaurants")
        result = await session.call_tool("search_restaurants", params)
        dishes = [] if result.isError else result.structuredContent["dishes"][:4]
        yield event(reply="Which would you like?" if dishes else "No matches. What would you like to change?",
                    dishes=dishes)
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
                        async for chunk in respond(message, session):
                            yield chunk
        except Exception:
            yield event(reply="Connection interrupted. Check your cart before retrying.")

    return StreamingResponse(stream(), media_type="text/event-stream")
