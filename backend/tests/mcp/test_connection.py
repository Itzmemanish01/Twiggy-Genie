import os

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


@pytest.mark.asyncio
async def test_public_routes():
    base_url = os.getenv("TEST_API_URL", "http://127.0.0.1:8000").rstrip("/")
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{base_url}/health")
        response.raise_for_status()
        assert response.json()["status"] == "ok"

        assert (await client.post(f"{base_url}/mcp")).status_code == 401
        profile = {"city": "Bengaluru", "diet": "veg", "allergens": ["peanuts"], "budget": 2500}
        tokens = [(await client.post(f"{base_url}/api/eval/token", json=profile)).json()["token"]
                  for _ in range(2)]
        users = []
        for token in tokens:
            client.headers["Authorization"] = f"Bearer {token}"
            users.append((await client.get(f"{base_url}/api/profile")).json())
        assert users[0]["id"] != users[1]["id"]
        assert users[0]["allergens"] == ["peanut"]
        order = await check_mcp(base_url, client)
        client.headers["Authorization"] = f"Bearer {tokens[0]}"
        assert (await client.post(f"{base_url}/api/view_cart")).json()["items"] == []
        response = await client.post(f"{base_url}/api/track_order", params={"order_id": order})
        assert response.status_code == 422


async def check_mcp(base_url, client):
    async with streamable_http_client(f"{base_url}/mcp", http_client=client) as (read, write, _):
        async with ClientSession(read, write) as session:
            result = await session.initialize()
            assert result.serverInfo.name == "Twiggy"
            call = session.call_tool
            assert len((await session.list_tools()).tools) >= 8
            for dish in ["D0002", "D0010"]:
                assert (await call("add_to_cart", {"dish_id": dish})).isError
            first = await call("add_to_cart", {"dish_id": "D0001"})
            assert first.structuredContent["total"] == 343
            preview = (await call("preview_order", {})).structuredContent
            assert (await call("edit_cart", {"dish_id": "D0001", "quantity": 8})).isError
            assert (await call("view_cart", {})).structuredContent["total"] == 343
            await call("edit_cart", {"dish_id": "D0001", "quantity": 6})
            args = {"confirmation_id": preview["confirmation_id"], "confirm_high_value": True}
            assert (await call("place_order", args)).isError
            args = {"confirmation_id": (await call("preview_order", {})).structuredContent["confirmation_id"]}
            assert (await call("place_order", args)).isError
            args["confirm_high_value"] = True
            placed = (await call("place_order", args)).structuredContent
            assert placed["status"] == "PLACED"
            assert (await call("place_order", args)).isError
            ref = {"order_id": placed["order_id"]}
            assert (await call("cancel_order", ref)).structuredContent["status"] == "CANCELLED"
            assert (await call("track_order", ref)).structuredContent["status"] == "CANCELLED"
            history = (await call("list_orders", {})).structuredContent["orders"]
            assert len(history) == 1 and history[0]["order_id"] == placed["order_id"]
            assert history[0]["status"] == "CANCELLED" and not history[0]["can_cancel"]
            return placed["order_id"]
