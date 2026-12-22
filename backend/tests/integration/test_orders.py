import json
import os

import httpx

BASE = os.getenv("TEST_API_URL", "http://127.0.0.1:8000")
PROFILE = {"city": "Bengaluru", "diet": "veg", "budget": 1000}


def preview(client):
    client.post("/api/add_to_cart", params={"dish_id": "D0001"}).raise_for_status()
    return client.post("/api/preview_order").json()["confirmation_id"]


def place(client):
    return client.post("/api/place_order", params={"confirmation_id": preview(client)}).json()


def test_order_history_and_events_are_per_user():
    with httpx.Client(base_url=BASE, timeout=12) as client:
        assert client.get("/api/orders/events").status_code == 401
        first, second = [client.post("/api/eval/token", json=PROFILE).json()["token"] for _ in range(2)]
        client.headers["Authorization"] = "Bearer " + first
        older = place(client)
        newer = place(client)
        with client.stream("GET", "/api/orders/events") as response:
            assert response.headers["content-type"].startswith("text/event-stream")
            events = (json.loads(line[6:])["orders"] for line in response.iter_lines()
                      if line.startswith("data: "))
            assert [o["order_id"] for o in next(events)] == [newer["order_id"], older["order_id"]]
            assert newer["can_cancel"] and newer["delivery_at"] > newer["placed_at"]
            client.post("/api/cancel_order", params={"order_id": older["order_id"]}).raise_for_status()
            orders = next(batch for batch in events if batch[1]["status"] == "CANCELLED")
            assert orders[0]["status"] in {"PLACED", "ACCEPTED", "PREPARING"}
            assert orders[1]["status"] == "CANCELLED" and not orders[1]["can_cancel"]

        stale = preview(client)
        client.post("/api/profile", json={**PROFILE, "city": "Delhi"}).raise_for_status()
        assert client.post("/api/view_cart").json()["items"] == []
        assert client.post("/api/place_order", params={"confirmation_id": stale}).status_code == 422
        saved = client.post("/api/list_orders").json()["orders"]
        assert [o["order_id"] for o in saved] == [newer["order_id"], older["order_id"]]
        assert saved[1]["status"] == "CANCELLED"
        assert orders[0]["cart"]["address"] == "Bengaluru"

        client.headers["Authorization"] = "Bearer " + second
        assert client.post("/api/list_orders").json()["orders"] == []
        assert json.loads(client.get("/api/orders/events").text[6:])["orders"] == []
        assert client.post("/api/cancel_order", params={"order_id": newer["order_id"]}).status_code == 422
