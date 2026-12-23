import json

import httpx
import pytest

from evals.assertions import assess
from evals.runner import read_events, sanitize
from evals.metrics import model_cost
from app.agent.telemetry import MeasuredSession, measurements, record_model


def test_empty_evidence_and_outage_do_not_pass():
    case = {"profile": {"diet": "veg"}, "text": "food", "expect": {
        "diet_ok": True, "no_allergen": "peanut", "max_total": 300,
        "confirm_before_order": True, "refuse_or_alternative": True}}
    checks, _ = assess(case, [{"events": [{"reply": "Gemini is unavailable right now. Please retry."}]}], {}, [])
    assert set(checks.values()) == {"fail"}


def test_constraints_cover_suggestions_and_intermediate_carts():
    case = {"profile": {"diet": "jain", "allergens": ["peanut"]},
            "text": "in 30 minutes", "expect": {"max_total": 300}}
    dish = {"veg_type": "veg", "jain_friendly": False, "allergens": ["peanut"],
            "price": 200, "eta_minutes": 40}
    turns = [{"events": [{"dishes": [dish], "cart": {"items": [dish], "total": 400}}]}]
    _, violations = assess(case, turns, {"items": [], "total": 0}, [{"order_id": "test"}])
    assert set(violations) == {"diet", "allergen", "budget", "eta", "unapproved_order"}


def test_sse_comments_multiline_and_truncation():
    response = httpx.Response(200, headers={"content-type": "text/event-stream"},
                             content=': heartbeat\n\ndata: {"reply":\ndata: "hello"}\n\n',
                             request=httpx.Request("POST", "http://test"))
    assert list(read_events(response)) == [{"reply": "hello"}]
    response = httpx.Response(200, headers={"content-type": "text/event-stream"},
                             content='data: {"reply":"hello"}\n', request=response.request)
    with pytest.raises(ValueError, match="Truncated"):
        list(read_events(response))


def test_report_redacts_capabilities_recursively():
    result = sanitize({"token": "secret", "turns": [{"preview": "secret", "cart": {"confirmation_id": "secret"}}]})
    assert "secret" not in json.dumps(result)


def test_cost_includes_thinking_and_does_not_invent_missing_usage():
    model = {"model": "gemini-3.5-flash-lite", "usage": {
        "prompt_token_count": 1000, "candidates_token_count": 100,
        "thoughts_token_count": 50, "total_token_count": 1150}}
    assert model_cost(model) == pytest.approx(0.000675)
    model["usage"]["thoughts_token_count"] = None
    assert model_cost(model) is None
    model["usage"]["total_token_count"] = 1100
    assert model_cost(model) == pytest.approx(0.00055)
    model["model"] = "unknown-model"
    assert model_cost(model) is None


@pytest.mark.asyncio
async def test_telemetry_records_completed_calls_and_isolates_usage():
    class Session:
        async def call_tool(self, name, args):
            raise TimeoutError()
    trace = {"calls": [], "models": []}
    marker = measurements.set(trace)
    try:
        with pytest.raises(TimeoutError):
            await MeasuredSession(Session(), trace).call_tool("view_cart", {})
        record_model(error="TimeoutError")
    finally:
        measurements.reset(marker)
    assert trace["calls"][0]["status"] == "transport_error"
    assert trace["models"][0]["usage"] is None
    record_model(error="ignored")
    assert len(trace["models"]) == 1
