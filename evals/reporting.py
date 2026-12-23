import json
from pathlib import Path
from statistics import mean
from .metrics import PRICING, model_cost


def report(path, metadata, results):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    complete = [r for r in results if r.get("telemetry_available")]
    models = [m for r in results for t in r.get("turns", []) for e in t["events"]
              for m in e.get("telemetry", {}).get("models", [])]
    usage = [m["usage"] for m in models if m.get("usage")]
    costs = [model_cost(m) for m in models]
    summary = {
        "cases": len(results), "passed": sum(r["status"] == "pass" for r in results),
        "failed": sum(r["status"] == "fail" for r in results),
        "inconclusive": sum(r["status"] == "inconclusive" for r in results),
        "errors": sum(r["status"] == "error" for r in results),
        "task_success_rate": sum(r["status"] == "pass" for r in results) / len(results) if results else None,
        "constraint_violations": sum(len(r.get("violations", [])) for r in results),
        "average_tool_calls": mean(r["tool_calls"] for r in complete) if complete else None,
        "tool_metric_cases": len(complete),
        "average_latency_seconds": mean(r["latency_seconds"] for r in results) if results else None,
        "estimated_paid_tier_cost_usd": round(sum(costs), 8) if len(complete) == len(results) and all(c is not None for c in costs) else None,
        "actual_billed_cost_usd": None,
        "pricing": PRICING,
        "model_calls": len(models) if complete else None,
        "model_calls_missing_usage": sum(not m.get("usage") for m in models),
        "observed_tokens": {key: sum(u[key] for u in usage if u.get(key) is not None)
                            if any(u.get(key) is not None for u in usage) else None
                            for key in ("prompt_token_count", "candidates_token_count", "thoughts_token_count", "total_token_count")},
        "cost_note": "Standard paid-tier equivalent from observed tokens, including thinking. Actual billing/tier unknown. Missing usage or unsupported model makes estimate null.",
    }
    payload = {**metadata, "summary": summary, "results": results}
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Genie evaluation", "", f"Target: {metadata['base_url']}",
             f"Cases file SHA-256: `{metadata['cases_sha256']}`", "",
             "```json", json.dumps(summary, indent=2), "```", "",
             "| Case | Status | Unmet checks / errors | Violations |", "| --- | --- | --- | --- |"]
    for r in results:
        reasons = ", ".join(k + ": " + v for k, v in r.get("checks", {}).items() if v != "pass")
        lines.append(f"| {r['id']} | {r['status']} | {reasons or r.get('error', '')} | {', '.join(r.get('violations', []))} |")
    lines += ["", "Unknown and inconclusive checks remain in the success-rate denominator.",
              "Latency includes profile creation, chat turns and read-only verification; excludes inter-case delay.",
              "Tool counts measure agent MCP calls, excluding runner verification HTTP requests."]
    path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload
