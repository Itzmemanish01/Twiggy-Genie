import os

import httpx


def test_nonveg_discovery_and_menu_agree():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000")) as client:
        profile = {"city": "Bengaluru", "diet": "nonveg", "budget": 500, "allergens": ["peanut"]}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"

        dishes = client.post("/api/search_restaurants", params={"limit": 500}).json()["dishes"]
        assert len({d["cuisine"] for d in dishes[:3]}) == 3
        assert len({d["restaurant_id"] for d in dishes}) > 5
        for dish in dishes:
            assert dish["is_open"] and dish["price"] <= 500
            assert dish["veg_type"] == "nonveg" and "peanut" not in dish["allergens"]

        menu = client.post("/api/get_menu", params={"restaurant_id": "R001"}).json()["dishes"]
        assert menu and all(d["veg_type"] == "nonveg" for d in menu)
        assert client.post("/api/add_to_cart", params={"dish_id": "D0001"}).status_code == 422
        assert client.post("/api/add_to_cart", params={"dish_id": "D0002"}).status_code == 200
