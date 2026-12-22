import pytest

from app.agent.profile_edits import profile_edit


@pytest.mark.parametrize("message, pending, expected", [
    ("Please switch to non-vegetarian", None, {"diet": "nonveg"}),
    ("update my diet preference from veg to Jain", None, {"diet": "jain"}),
    ("My budget is now ₹1,000", None, {"budget": 1000}),
    ("increase my budget by 200", None, {"budget": 700}),
    ("Set my location to Bangalore", None, {"city": "Bengaluru"}),
    ("I’m in Mumbai now", None, {"city": "Mumbai"}),
    ("Change my diet to vegetarian and my budget to 400", None, {"diet": "veg", "budget": 400}),
    ("add peanuts and soy to my allergies", None, {"exclude": ["peanut", "soy"]}),
    ("Non veg", "diet", {"diet": "nonveg"}),
    ("₹800", "budget", {"budget": 800}),
    ("Tree nuts", "exclude", {"exclude": ["tree_nut"]}),
])
def test_explicit_edits_and_followups(message, pending, expected):
    assert profile_edit(message, pending, 500).changes == expected


@pytest.mark.parametrize("message", [
    "under 400", "I want lunch under 500", "500", "something spicy in 20 minutes",
    "show me non-veg restaurants", "make it two", "Don't change my diet to non-veg",
    "what if I update my budget to 900?", "show meals in Mumbai", "no peanuts",
])
def test_meal_requests_do_not_change_the_profile(message):
    assert profile_edit(message) is None


def test_questions_and_invalid_inputs_do_not_save_values():
    assert profile_edit("I want to update my diet preference").ask == "diet"
    assert profile_edit("Set my delivery city to an unknown city").ask == "city"
    assert profile_edit("set my budget to -500").ask == "budget"
    assert profile_edit("something under 200", "budget") is None
    assert not profile_edit("Never mind", "budget").changes
