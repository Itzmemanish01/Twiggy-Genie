"""Standard paid-tier equivalent, not an invoice or a claim about account billing."""
PRICING = {
    "model": "gemini-3.5-flash-lite", "input_per_million": 0.30,
    "output_per_million": 2.50, "cached_input_per_million": 0.03,
    "verified_on": "2026-12-22",
    "source": "https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite",
}


def model_cost(model):
    usage = model.get("usage")
    if model.get("model") != PRICING["model"] or not usage or model.get("error"):
        return None
    prompt, output, total = (usage.get(k) for k in (
        "prompt_token_count", "candidates_token_count", "total_token_count"))
    if any(v is None for v in (prompt, output, total)):
        return None
    thoughts = usage.get("thoughts_token_count")
    # Missing optional fields are zero only when the total independently agrees.
    if thoughts is None:
        if total != prompt + output:
            return None
        thoughts = 0
    cached = usage.get("cached_content_token_count") or 0
    if cached > prompt or total != prompt + output + thoughts:
        return None
    return ((prompt - cached) * PRICING["input_per_million"] +
            cached * PRICING["cached_input_per_million"] +
            (output + thoughts) * PRICING["output_per_million"]) / 1_000_000
