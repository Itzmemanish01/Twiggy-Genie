"""Verify a deployed Twiggy server with the official SDK and MCP Inspector.

Creates a disposable guest session; never places an order or records credentials.
Inspector must already be installed. See docs/MCP_CLIENTS.md.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


EXPECTED_TOOLS = {
    "search_restaurants", "list_dish_names", "get_menu", "add_allergens",
    "update_preferences", "add_to_cart", "edit_cart", "view_cart",
    "preview_order", "place_order", "list_orders", "track_order", "cancel_order",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


async def verify(base, inspector):
    report = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "api": base}
    async with httpx.AsyncClient(base_url=base, timeout=45) as client:
        health = await client.get("/health")
        require(health.status_code == 200 and health.json()["status"] == "ok", "Health failed")
        require((await client.post("/mcp")).status_code == 401, "Unauthenticated MCP was accepted")
        client.headers["Authorization"] = "Bearer invalid-phase4-verification-token"
        require((await client.post("/mcp")).status_code == 401, "Invalid bearer was accepted")
        del client.headers["Authorization"]
        response = await client.post("/api/eval/token", json={
            "city": "Bengaluru", "diet": "veg", "budget": 500, "allergens": ["peanut"],
        })
        response.raise_for_status()
        token = response.json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"
        try:
            async with streamable_http_client(f"{base}/mcp", http_client=client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    initialized = await session.initialize()
                    listing = await session.list_tools()
                    names = {tool.name for tool in listing.tools}
                    require(names == EXPECTED_TOOLS, "Unexpected SDK tool list")
                    require(all(tool.inputSchema.get("type") == "object" for tool in listing.tools),
                            "Missing object input schema")
                    cart = await session.call_tool("view_cart", {})
                    require(not cart.isError and cart.structuredContent["items"] == [], "Fresh cart is not empty")
                    report["sdk"] = {"server": initialized.serverInfo.name,
                                     "protocol": initialized.protocolVersion,
                                     "tools": sorted(names), "empty_cart": "pass"}
            with tempfile.TemporaryDirectory(prefix="twiggy-inspector-") as directory:
                config = Path(directory) / "mcp.json"
                config.write_text(json.dumps({"mcpServers": {"twiggy": {
                    "type": "streamable-http", "url": f"{base}/mcp",
                    "headers": {"Authorization": f"Bearer {token}"},
                }}}), encoding="utf-8")
                common = ["node", str(inspector), "--cli", "--config", str(config), "--server", "twiggy"]
                checks = {}
                for method, extra in [("tools/list", []), ("tools/call", ["--tool-name", "view_cart"])]:
                    result = await asyncio.to_thread(subprocess.run, common + ["--method", method] + extra,
                                                     capture_output=True, text=True, timeout=90)
                    # Do not echo subprocess output: clients can include credentials in diagnostics.
                    require(result.returncode == 0, f"Inspector {method} failed (exit {result.returncode})")
                    payload = json.loads(result.stdout)
                    if method == "tools/list":
                        require({t["name"] for t in payload["tools"]} == EXPECTED_TOOLS, "Inspector discovery mismatch")
                    else:
                        require(not payload.get("isError"), "Inspector tool returned an error")
                        structured = payload.get("structuredContent")
                        if structured is None:
                            structured = json.loads(next(c["text"] for c in payload["content"] if c["type"] == "text"))
                        require(structured["items"] == [], "Inspector cart is not empty")
                    checks[method] = "pass"
                report["inspector"] = checks
        finally:
            logout = await client.post("/api/logout")
            require(logout.status_code == 204, "Verification session cleanup failed")
        require((await client.post("/mcp")).status_code == 401, "Revoked session was accepted")
    report["authentication"] = {"missing": "rejected", "invalid": "rejected", "revoked": "rejected"}
    report["result"] = "pass"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", required=True)
    parser.add_argument("--inspector", type=Path, required=True, help="Inspector launcher index.js")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    require(args.inspector.is_file(), "Inspector launcher does not exist")
    report = asyncio.run(verify(args.api.rstrip("/"), args.inspector.resolve()))
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
