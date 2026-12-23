import json
import os

import httpx


def test_servings_survive_selection_and_telemetry_does_not_replace_reply():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=60) as client:
        profile = {"city": "Mumbai", "diet": "nonveg", "budget": 1000}
        token = client.post("/api/eval/token", json=profile).raise_for_status().json()["token"]
        client.headers.update({"Authorization": "Bearer " + token, "X-Twiggy-Evaluation": "1"})
        def ask(text):
            response = client.post("/api/chat", json={"text": text}).raise_for_status()
            return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        shown = ask("chicken biryani for two")
        assert any(e.get("dishes") for e in shown)
        assert shown[-1]["telemetry"]["calls"]
        added = ask("add the first one")
        cart = next(e["cart"] for e in reversed(added) if e.get("cart"))
        assert cart["items"][0]["quantity"] == 2
        assert cart["total"] <= 1000
        assert not client.post("/api/list_orders").json()["orders"]
        client.headers.pop("X-Twiggy-Evaluation")
        preview = ask("checkout")
        assert preview[-1]["preview"] and "telemetry" not in preview[-1]
