"""Checkout invariants exercised with fresh diners on the configured test service."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path

import httpx
import psycopg
import pytest
from dotenv import dotenv_values


@contextmanager
def diner(**profile):
    base = os.getenv("TEST_API_URL", "http://127.0.0.1:8000")
    with httpx.Client(base_url=base, timeout=30) as client:
        response = client.post("/api/eval/token", json={"city": "Bengaluru", "diet": "veg",
                                                        "budget": 2500, **profile})
        client.headers["Authorization"] = "Bearer " + response.raise_for_status().json()["token"]
        try:
            yield client
        finally:
            client.post("/api/logout")


def preview(client, quantity):
    client.post("/api/add_to_cart", params={"dish_id": "D0001", "quantity": quantity}).raise_for_status()
    return client.post("/api/preview_order").raise_for_status().json()["confirmation_id"]


def submit(client, confirmation, extra=False):
    return client.post("/api/place_order", params={"confirmation_id": confirmation,
                                                    "confirm_high_value": extra})


def test_two_distinct_approvals_and_duplicate_delivery():
    with diner() as client, diner() as other:
        ref = preview(client, 6)
        assert submit(client, ref, True).status_code == 422
        assert submit(other, ref).status_code == 422
        assert submit(client, ref, True).status_code == 422
        assert "additional confirmation" in submit(client, ref).json()["detail"]
        assert not client.post("/api/list_orders").json()["orders"]
        # A double click on the final approval must produce exactly one receipt.
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: submit(client, ref, True), range(2)))
        assert sorted(r.status_code for r in responses) == [200, 422]
        orders = client.post("/api/list_orders").json()["orders"]
        assert len(orders) == 1 and orders[0]["cart"]["total"] == 2058
        assert submit(client, ref, True).status_code == 422


def test_approval_is_scoped_to_preview_and_cart_revision():
    with diner() as client:
        first = preview(client, 6)
        assert "additional confirmation" in submit(client, first).json()["detail"]
        second = client.post("/api/preview_order").raise_for_status().json()["confirmation_id"]
        assert submit(client, second, True).status_code == 422
        client.post("/api/edit_cart", params={"dish_id": "D0001", "quantity": 7}).raise_for_status()
        assert submit(client, first, True).status_code == 422
        assert not client.post("/api/list_orders").json()["orders"]


def test_chat_high_value_review_approval_and_receipt():
    with diner() as client:
        client.post("/api/add_to_cart", params={"dish_id": "D0001", "quantity": 6}).raise_for_status()

        def ask(text, **kwargs):
            response = client.post("/api/chat", json={"text": text, **kwargs}).raise_for_status()
            return [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")][-1]

        review = ask("checkout")
        question = ask("show my cart", preview=review["preview"])
        assert "order" not in question
        prompt = ask("yes", preview=review["preview"])
        assert prompt["extra"] and prompt["preview"] == review["preview"]
        assert not client.post("/api/list_orders").json()["orders"]
        receipt = ask("yes again", preview=prompt["preview"])
        assert receipt["order"] == client.post("/api/list_orders").json()["orders"][0]["order_id"]
        client.post("/api/cancel_order", params={"order_id": receipt["order"]}).raise_for_status()


@pytest.mark.skipif(os.getenv("LOCAL_EXPIRY_TEST") != "1", reason="requires matching local test database")
def test_expiry_at_database_clock_after_first_approval():
    from urllib.parse import urlsplit
    backend = Path(__file__).resolve().parents[2]
    url = os.getenv("DATABASE_URL") or dotenv_values(backend / ".env")["DATABASE_URL"]
    assert urlsplit(url).hostname in {"localhost", "127.0.0.1"}
    with diner() as client:
        ref = preview(client, 6)
        assert "additional confirmation" in submit(client, ref).json()["detail"]
        with psycopg.connect(url) as db:
            updated = db.execute("UPDATE order_confirmations SET expires_at=clock_timestamp() WHERE id=%s", (ref,))
            assert updated.rowcount == 1
        assert submit(client, ref, True).status_code == 422
        assert not client.post("/api/list_orders").json()["orders"]


@pytest.mark.parametrize("diet,excluded", [
    ("jain", ["dairy", "peanut"]), ("eggetarian", ["egg", "gluten"]),
    ("nonveg", ["shellfish", "soy"]), ("veg", ["tree_nut"]),
])
def test_profile_constraints_hold_across_search_and_cart(diet, excluded):
    with diner(diet=diet, allergens=excluded, budget=500) as client:
        rows = client.post("/api/search_restaurants", params={"max_price": 900}).raise_for_status().json()["dishes"]
        assert rows
        for row in rows:
            assert not set(excluded).intersection(row["allergens"])
            assert row["is_open"] and row["price"] <= 500
            assert row["veg_type"] in ({"veg", "egg"} if diet == "eggetarian" else
                                       {"veg"} if diet == "jain" else {diet})
            if diet == "jain":
                assert row["jain_friendly"]
        row = rows[0]
        args = {"dish_id": row["dish_id"], "quantity": 1}
        before = client.post("/api/add_to_cart", params=args).raise_for_status().json()
        args["quantity"] = int(500 // row["price"]) + 1
        assert client.post("/api/edit_cart", params=args).status_code == 422
        assert client.post("/api/view_cart").json() == before
