import pytest
from pydantic import ValidationError

from app.agent import actions


@pytest.mark.parametrize("text,kind,qty", [
    ("please add the second dish you suggested", "add", 1),
    ("Add two plates of paneer", "add", 2),
    ("make it two", "set", 2),
    ("set D0001 3", "set", 3),
    ("swap the paneer for something less spicy", "swap", 1),
    ("remove the dosa from my cart", "remove", 1),
    ("show me my cart", "view", 1),
    ("place my order", "preview", 1),
    ("find something similar but cheaper", "compare", 1),
])
def test_parse(text, kind, qty):
    action = actions.parse(text, True)
    assert (action.action, action.quantity) == (kind, qty)


def test_no_implicit_purchase_or_unbounded_quantity():
    for request in ("don't add that", "order something under 300", "yes", "make it 101", "add 0 dosa"):
        assert actions.parse(request, True) is None
    for args in (dict(action="place_order"), dict(action="set", quantity=101),
                 dict(action="add", dish_id="D0001")):
        with pytest.raises(ValidationError):
            actions.Action(**args)


def test_resolve_ambiguity_and_focus():
    rows = [dict(dish_id=f"D000{i}", name=f"Paneer {i}", restaurant="Cafe", spice_level=i, price=150)
            for i in range(1, 4)]
    assert actions.resolve("the second one", rows) == [rows[1]]
    assert actions.resolve("last", rows) == [rows[-1]]
    assert actions.resolve("cheapest", rows) == rows
    assert actions.resolve("the paneer", rows) == rows
    assert actions.resolve("it", rows, "D0003") == [rows[-1]]
    assert not actions.resolve("fifth", rows)
    assert actions.alternatives("something less spicy", rows[1], rows) == rows[:1]
    assert actions.alternatives("cheaper", rows[1], rows) == []


def test_pending_selection_is_scoped_to_candidates():
    row = dict(dish_id="D0001", name="Paneer", restaurant="Cafe", price=140, spice_level=1)
    context = {}
    actions.ask(context, actions.Action(action="remove"), [row], "Which dish?")
    pending = context["_choice"]
    assert actions.answer("second", pending) is None
    assert actions.answer("1", pending) == actions.Action(action="remove", target="D0001")
