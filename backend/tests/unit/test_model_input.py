import json

from app.agent.chat import model_search_input
from app.core.accounts import current_user


def test_free_text_restaurant_metadata_stays_out_of_model_input():
    marker = "restaurant-description-canary"
    row = {"name": "Dosa", "price": 100, "quantity": 1, "spice_level": 2,
           "description": marker, "restaurant": marker}
    token = current_user.set({"city": "Pune", "budget": 500, "diet": "veg", "address": marker})
    try:
        payload = model_search_input("lunch", {"max_price": 200, "_shown": [row], "description": marker},
                                     {"question": "Which cuisine?", "description": marker},
                                     ["Dosa"], [row], [row])
    finally:
        current_user.reset(token)
    assert marker not in json.dumps(payload)
    assert payload["previous_search"] == {"max_price": 200}
    assert payload["cart"][0]["name"] == "Dosa"
