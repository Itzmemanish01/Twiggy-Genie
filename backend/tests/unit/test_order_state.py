from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.services.commerce import describe_order


@pytest.mark.parametrize("seconds, expected, can_cancel", [
    (0, "PLACED", True),
    (60, "ACCEPTED", True),
    (120, "PREPARING", True),
    (179, "PREPARING", True),
    (180, "OUT_FOR_DELIVERY", False),
    (240, "DELIVERED", False),
    (3600, "DELIVERED", False),
])
def test_simulated_order_boundaries(seconds, expected, can_cancel):
    placed = datetime(2026, 12, 21, tzinfo=timezone.utc)
    row = {
        "id": uuid4(), "placed_at": placed, "cancelled": False,
        "snapshot": {"address": "Bengaluru", "items": [], "total": 0,
                     "extra_confirmation_required": False},
    }
    now = placed + timedelta(seconds=seconds)
    order = describe_order(row, now)
    assert order.status == expected
    assert order.can_cancel is can_cancel
    assert order.delivery_at == placed + timedelta(minutes=4)

    row["cancelled"] = True
    cancelled = describe_order(row, now)
    assert cancelled.status == "CANCELLED"
    assert not cancelled.can_cancel
