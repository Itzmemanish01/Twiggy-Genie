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
        profile = {"city": "Bengaluru", "diet": "veg", "allergens": ["peanuts"]}
        tokens = [(await client.post(f"{base_url}/api/eval/token", json=profile)).json()["token"]
                  for _ in range(2)]
        users = []
        for token in tokens:
            client.headers["Authorization"] = f"Bearer {token}"
            users.append((await client.get(f"{base_url}/api/profile")).json())
        assert users[0]["id"] != users[1]["id"]
        assert users[0]["allergens"] == ["peanut"]
        await check_mcp(base_url, client)


async def check_mcp(base_url, client):
    async with streamable_http_client(f"{base_url}/mcp", http_client=client) as (read, write, _):
        async with ClientSession(read, write) as session:
            result = await session.initialize()
            assert result.serverInfo.name == "Twiggy"
            await session.list_tools()
