"""Exercise chat → MCP → Postgres, including state between independent requests."""
import json
import os

import httpx
import pytest


@pytest.fixture
def diner():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=45) as client:
        profile = {"city": "Bengaluru", "diet": "veg", "budget": 1400}
        token = client.post("/api/eval/token", json=profile).raise_for_status().json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def ask(text, **extra):
            response = client.post("/api/chat", json={"text": text, **extra}).raise_for_status()
            events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
            assert "interrupted" not in events[-1].get("reply", "")
            return events[-1]

        yield ask, client


def test_reference_quantity_checkout_and_removal(diner):
    ask, client = diner
    shown = ask("something under 500")["dishes"]
    item = shown[1]
    added = ask("Please add the second dish you suggested")["cart"]
    assert added["items"][0]["dish_id"] == item["dish_id"]
    assert ask("make it two")["cart"]["total"] == item["price"] * 2
    assert item["name"] in ask("show me my cart")["reply"]
    preview = ask("please place my order")
    assert preview["preview"] and item["name"] in preview["reply"]
    assert not client.post("/api/list_orders").json()["orders"]
    assert ask("remove the " + item["name"] + " from my cart")["cart"]["items"] == []
    assert "order" not in ask("yes", preview=preview["preview"])
    assert not client.post("/api/list_orders").json()["orders"]


def test_clarify_before_writing_and_respect_budget(diner):
    ask, client = diner
    rows = ask("something under 500")["dishes"]
    prompt = ask("add that one")
    assert prompt["reply"].count("?") == 1 and prompt["choices"]
    assert not client.post("/api/view_cart").json()["items"]
    assert ask("last")["cart"]["items"][0]["dish_id"] == rows[-1]["dish_id"]
    assert "budget" in ask("make it 99")["reply"]
    assert client.post("/api/view_cart").json()["items"][0]["quantity"] == 1


def test_swap_from_live_menu_preserves_quantity_and_invalidates_preview(diner):
    ask, client = diner
    options = client.post("/api/search_restaurants", params={"max_price": 500, "limit": 500}).json()["dishes"]
    source = next(d for d in options if any(r["restaurant_id"] == d["restaurant_id"]
                  and r["spice_level"] < d["spice_level"] for r in options))
    ask("add " + source["dish_id"])
    ask("make it two")
    preview = ask("checkout")["preview"]
    proposal = ask("swap the " + source["name"] + " for something less spicy")
    assert proposal["choices"]
    assert client.post("/api/view_cart").json()["items"][0]["dish_id"] == source["dish_id"]
    updated = ask(proposal["choices"][0])["cart"]
    assert len(updated["items"]) == 1
    replacement = updated["items"][0]
    assert replacement["quantity"] == 2 and replacement["spice_level"] < source["spice_level"]
    assert replacement["restaurant_id"] == source["restaurant_id"]
    assert "order" not in ask("yes", preview=preview)
    fail = ask("replace it with an impossible dish")
    assert "unchanged" in fail["reply"]
    assert client.post("/api/view_cart").json()["items"] == updated["items"]


def test_cheapest_and_cancel_clarification(diner):
    ask, client = diner
    shown = ask("something under 500")["dishes"]
    prompt = ask("add that")
    assert "choices" in prompt
    ask("Never mind")
    assert not client.post("/api/view_cart").json()["items"]
    result = ask("add the cheapest option and show me the total")
    if result.get("choices"):
        result = ask("first")
    assert result["cart"]["total"] == min(r["price"] for r in shown)
    assert "Total" in result["reply"]


def test_comparison_and_multiple_edits_do_not_mutate_cart(diner):
    ask, client = diner
    before = ask("add D0001")["cart"]
    cheaper = ask("find something similar but cheaper")["dishes"]
    assert cheaper and all(d["price"] < before["total"] for d in cheaper)
    assert all(d["cuisine"] == before["items"][0]["cuisine"] for d in cheaper)
    question = ask("make it two and remove the dosa")
    assert question["reply"].count("?") == 1
    assert client.post("/api/view_cart").json()["items"] == before["items"]
    assert "order" not in ask("yes")


def test_invalid_choice_cannot_fall_back_to_the_previous_menu(diner):
    ask, client = diner
    ask("something under 500")
    ask("add that one")
    assert "choices" in ask("99")
    assert "choices" in ask("99")
    assert not client.post("/api/view_cart").json()["items"]
