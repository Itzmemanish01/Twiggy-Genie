import json
import os

import httpx


def test_demo_chat():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=30) as client:
        profile = {"city": "Bengaluru", "diet": "veg", "budget": 1000}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def chat(text, **kwargs):
            response = client.post("/api/chat", json={"text": text, **kwargs})
            response.raise_for_status()
            return [json.loads(line[6:]) for line in response.text.splitlines() if line]

        assert chat("dosa under 400")[-1]["dishes"]
        assert chat("Add D0001")[-1]["cart"]["total"] == 343
        assert chat("make it two")[-1]["cart"]["total"] == 686
        preview = chat("preview")[-1]["preview"]
        order = chat("yes", preview=preview)[-1]["order"]
        assert chat("track", order=order)[-1]["reply"] == "Placed"


def test_followup_allergy_filters_menu_cart_and_checkout():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=30) as client:
        profile = {"city": "Bengaluru", "diet": "veg", "budget": 1000, "allergens": ["soy"]}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def chat(text):
            response = client.post("/api/chat", json={"text": text})
            response.raise_for_status()
            return [json.loads(line[6:]) for line in response.text.splitlines() if line]

        chat("hey i wanted a meal under 300 rupees")
        assert chat("add D0010")[-1]["cart"]["total"] == 228
        preview = chat("preview")[-1]["preview"]
        events = chat("i am allergen to peanut")
        assert "peanut" in events[-1]["reply"]
        assert "Removed" in events[-1]["reply"]
        assert client.get("/api/profile").json()["allergens"] == ["peanut", "soy"]
        assert client.post("/api/view_cart").json()["items"] == []
        assert client.post("/api/add_to_cart", params={"dish_id": "D0010"}).status_code == 422
        assert client.post("/api/place_order", params={"confirmation_id": preview}).status_code == 422
        for response in [events, chat("give me the options")]:
            assert response[-1]["dishes"]
            for dish in response[-1]["dishes"]:
                assert dish["price"] < 300
                assert not {"peanut", "soy"}.intersection(dish["allergens"])

        chat("I'm allergic to gluten and tree nuts")
        assert client.get("/api/profile").json()["allergens"] == ["gluten", "peanut", "soy", "tree_nut"]


def test_spice_question_and_fresh_browse():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=30) as client:
        profile = {"city": "Bengaluru", "diet": "veg", "budget": 500, "allergens": ["peanut"]}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def ask(text):
            response = client.post("/api/chat", json={"text": text})
            response.raise_for_status()
            return [json.loads(line[6:]) for line in response.text.splitlines() if line][-1]

        # In v1 Bengaluru has no eligible level-five dishes under ₹200.
        assert "spice level" in ask("something under 200 with spice level 5")["reply"]
        mild = ask("2")["dishes"]
        assert mild and all(d["spice_level"] == 2 and d["price"] < 200 for d in mild)
        for request in ("something under 500", "what is available today then"):
            options = ask(request)["dishes"]
            assert any(d["price"] >= 200 for d in options)
            assert all(d["price"] < 500 and d["veg_type"] == "veg" and "peanut" not in d["allergens"]
                       for d in options)
