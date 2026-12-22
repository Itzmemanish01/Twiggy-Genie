import json
import os

import httpx


def test_landing_defaults_chat_edits_and_checkout_agree():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=30) as client:
        start = {"city": "Bengaluru", "diet": "veg", "budget": 500, "allergens": ["peanut"]}
        token = client.post("/api/eval/token", json=start).json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def chat(text):
            response = client.post("/api/chat", json={"text": text})
            response.raise_for_status()
            return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]

        def profile():
            return client.get("/api/profile").json()

        initial = profile()
        dishes = chat("something under 300")[-1]["dishes"]
        assert dishes and all(d["price"] < 300 and d["veg_type"] == "veg" for d in dishes)
        assert profile() == initial
        chat("add D0001")
        old_preview = chat("preview")[-1]["preview"]
        assert "budget" in chat("I want to update my budget")[-1]["reply"]
        assert "choices" in chat("0")[-1]
        assert profile() == initial
        events = chat("₹800")
        assert events[0] == {"tool": "update_preferences"}
        assert profile()["budget"] == 800
        assert client.post("/api/view_cart").json()["total"] == 343
        assert client.post("/api/place_order", params={"confirmation_id": old_preview}).status_code == 422
        assert any(d["price"] >= 300 for d in client.post("/api/search_restaurants").json()["dishes"])

        assert "Non-veg" in chat("I want to update my diet preference")[-1]["choices"]
        assert profile()["diet"] == "veg"
        events = chat("non veg")
        assert "Removed" in events[-1]["reply"]
        assert any(e.get("cart", {}).get("items") == [] for e in events)
        assert events[-1]["dishes"] and all(d["veg_type"] == "nonveg" for d in events[-1]["dishes"])
        assert client.post("/api/add_to_cart", params={"dish_id": "D0001"}).status_code == 422

        changed = chat("Change my city to Delhi and my diet to Jain and budget to 600")
        assert next(e["profile"] for e in changed if "profile" in e) == {
            **start, "city": "Delhi", "diet": "jain", "budget": 600
        }
        assert profile()["id"] == initial["id"] and profile()["address"] == "Delhi"
        menu = client.post("/api/search_restaurants", params={"limit": 500}).json()["dishes"]
        assert changed[-1]["dishes"] and all(d in menu for d in changed[-1]["dishes"])
        assert all(d["jain_friendly"] and d["price"] <= 600 and "peanut" not in d["allergens"] for d in menu)

        chat("change my preferences")
        chat("Allergens")
        chat("Soy")
        assert set(profile()["allergens"]) == {"peanut", "soy"}
        chat("remove peanut from my allergies")
        assert set(profile()["allergens"]) == {"peanut", "soy"}
        chat("change city")
        chat("Never mind")
        assert profile()["city"] == "Delhi"


def test_budget_reduction_and_new_exclusion_apply_before_checkout():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=20) as client:
        start = {"city": "Bengaluru", "diet": "veg", "budget": 500}
        token = client.post("/api/eval/token", json=start).json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        client.post("/api/add_to_cart", params={"dish_id": "D0001"}).raise_for_status()
        text = "Set my budget to 300 and I am allergic to peanuts"
        response = client.post("/api/chat", json={"text": text})
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        assert next(event["profile"] for event in events if "profile" in event) == {
            **start, "budget": 300, "allergens": ["peanut"]
        }
        assert "Removed" in events[-1]["reply"]
        assert client.post("/api/view_cart").json()["items"] == []
        assert client.post("/api/add_to_cart", params={"dish_id": "D0001"}).status_code == 422
        assert client.post("/api/add_to_cart", params={"dish_id": "D0010"}).status_code == 422
