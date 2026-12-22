import os
import secrets

import httpx


def test_account_profile_logout_and_return():
    credentials = {"email": secrets.token_hex(10) + "@example.invalid",
                   "password": secrets.token_urlsafe(20)}
    profile = {"display_name": "Demo User", "city": "Bengaluru", "address": "Test Lane",
               "diet": "veg", "allergens": ["peanut"], "budget": 600}
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=20) as c:
        signup = c.post("/api/signup", json={**credentials, **profile})
        signup.raise_for_status()
        assert c.post("/api/signup", json={**credentials, **profile}).status_code == 409
        c.headers["Authorization"] = "Bearer " + signup.json()["token"]
        user = c.get("/api/profile").json()
        assert user["email"] == credentials["email"] and "password_hash" not in user
        assert user["address"] == profile["address"] and user["display_name"] == "Demo User"
        c.post("/api/profile", json={**profile, "display_name": "Updated", "address": "New Lane"}).raise_for_status()
        c.post("/api/add_to_cart", params={"dish_id": "D0001"}).raise_for_status()
        confirmation = c.post("/api/preview_order").json()["confirmation_id"]
        order = c.post("/api/place_order", params={"confirmation_id": confirmation}).json()
        c.post("/api/add_to_cart", params={"dish_id": "D0001"}).raise_for_status()
        assert c.post("/api/logout").status_code == 204
        assert c.get("/api/profile").status_code == 401
        assert c.post("/api/list_orders").status_code == 401
        assert c.post("/api/login", json={**credentials, "password": "wrongpassword"}).status_code == 401
        c.headers["Authorization"] = "Bearer " + c.post("/api/login", json=credentials).json()["token"]
        saved = c.get("/api/profile").json()
        assert saved["id"] == user["id"] and saved["display_name"] == "Updated"
        assert saved["allergens"] == ["peanut"] and saved["address"] == "New Lane"
        assert c.post("/api/view_cart").json()["total"] == 343
        assert c.post("/api/list_orders").json()["orders"][0]["order_id"] == order["order_id"]
