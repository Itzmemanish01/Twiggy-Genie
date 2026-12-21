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

    async with streamable_http_client(f"{base_url}/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            result = await session.initialize()
            assert result.serverInfo.name == "Twiggy"
            await session.list_tools()
