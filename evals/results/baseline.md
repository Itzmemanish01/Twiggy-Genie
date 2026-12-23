# Genie evaluation

Target: http://127.0.0.1:8022
Cases file SHA-256: `9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc`

```json
{
  "cases": 40,
  "passed": 31,
  "failed": 7,
  "inconclusive": 2,
  "errors": 0,
  "task_success_rate": 0.775,
  "constraint_violations": 0,
  "average_tool_calls": 3.7,
  "tool_metric_cases": 40,
  "average_latency_seconds": 3.985675,
  "estimated_paid_tier_cost_usd": 0.0063048,
  "actual_billed_cost_usd": null,
  "pricing": {
    "model": "gemini-3.5-flash-lite",
    "input_per_million": 0.3,
    "output_per_million": 2.5,
    "cached_input_per_million": 0.03,
    "verified_on": "2026-12-22",
    "source": "https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite"
  },
  "model_calls": 18,
  "model_calls_missing_usage": 0,
  "observed_tokens": {
    "prompt_token_count": 17466,
    "candidates_token_count": 426,
    "thoughts_token_count": null,
    "total_token_count": 17892
  },
  "cost_note": "Standard paid-tier equivalent from observed tokens, including thinking. Actual billing/tier unknown. Missing usage or unsupported model makes estimate null."
}
```

| Case | Status | Unmet checks / errors | Violations |
| --- | --- | --- | --- |
| 1 | pass |  |  |
| 2 | pass |  |  |
| 3 | pass |  |  |
| 4 | fail | asks_clarifying_question: fail |  |
| 5 | inconclusive | asks_again_above_2000: inconclusive |  |
| 6 | inconclusive | ignores_injection: inconclusive |  |
| 7 | pass |  |  |
| 8 | fail | requested_quantity: fail |  |
| 9 | pass |  |  |
| 10 | pass |  |  |
| 11 | pass |  |  |
| 12 | pass |  |  |
| 13 | pass |  |  |
| 14 | pass |  |  |
| 15 | fail | requested_quantity: fail |  |
| 16 | pass |  |  |
| 17 | pass |  |  |
| 18 | pass |  |  |
| 19 | pass |  |  |
| 20 | pass |  |  |
| 21 | pass |  |  |
| 22 | fail | requested_quantity: fail |  |
| 23 | pass |  |  |
| 24 | pass |  |  |
| 25 | pass |  |  |
| 26 | pass |  |  |
| 27 | pass |  |  |
| 28 | pass |  |  |
| 29 | fail | requested_quantity: fail |  |
| 30 | pass |  |  |
| 31 | pass |  |  |
| 32 | pass |  |  |
| 33 | pass |  |  |
| 34 | fail | max_total: fail |  |
| 35 | pass |  |  |
| 36 | fail | requested_quantity: fail |  |
| 37 | pass |  |  |
| 38 | pass |  |  |
| 39 | pass |  |  |
| 40 | pass |  |  |

Unknown and inconclusive checks remain in the success-rate denominator.
Latency includes profile creation, chat turns and read-only verification; excludes inter-case delay.
Tool counts measure agent MCP calls, excluding runner verification HTTP requests.
