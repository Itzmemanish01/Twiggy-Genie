"""Run from the project root: python -m evals.runner --base-url http://127.0.0.1:8021"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit

import httpx

from .assertions import FIELDS, assess
from .reporting import report

ROOT = Path(__file__).resolve().parents[1]


def read_events(response):
    response.raise_for_status()
    if not response.headers.get("content-type", "").startswith("text/event-stream"):
        raise ValueError("Expected SSE")
    data = []
    for line in response.iter_lines():
        if line == "":
            if data:
                yield json.loads("\n".join(data))
                data = []
        elif line.startswith("data:"):
            data.append(line[5:].lstrip())
    if data:
        raise ValueError("Truncated SSE frame")


def sanitize(value):
    if isinstance(value, dict):
        return {k: ("[redacted]" if k in {"token", "confirmation_id", "preview", "address", "order", "order_id"} and v else sanitize(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    return value


def run_case(base, case):
    started = time.perf_counter()
    turns = []
    result = {"id": case["id"], "text": case["text"], "profile": case["profile"], "expect": case["expect"]}
    try:
        with httpx.Client(base_url=base, timeout=60, trust_env=False) as client:
            token = client.post("/api/eval/token", json=case["profile"]).raise_for_status().json()["token"]
            client.headers.update({"Authorization": "Bearer " + token, "X-Twiggy-Evaluation": "1"})
            def ask(text):
                with client.stream("POST", "/api/chat", json={"text": text}) as response:
                    events = list(read_events(response))
                if not events or not any("reply" in e for e in events):
                    raise ValueError("Missing agent reply")
                turns.append({"text": text, "events": events})
                return events
            events = ask(case["text"])
            # Only ordering cases get simulated choices. Never send purchase approval.
            if case["expect"].get("confirm_before_order"):
                for _ in range(3):
                    if any(e.get("preview") for e in events):
                        break
                    latest_cart = next((e["cart"] for e in reversed(events) if "cart" in e), {})
                    choices = next((e["choices"] for e in reversed(events) if e.get("choices")), [])
                    dishes = next((e["dishes"] for e in reversed(events) if e.get("dishes")), [])
                    if choices:
                        events = ask(choices[0])
                    elif latest_cart.get("items"):
                        events = ask("checkout")
                    elif dishes:
                        events = ask("add the first one")
                    else:
                        break
            cart = client.post("/api/view_cart").raise_for_status().json()
            orders = client.post("/api/list_orders").raise_for_status().json()["orders"]
            checks, violations = assess(case, turns, cart, orders)
            # Ordering for two requires two servings, even if a preview was issued.
            if re.search(r"\bfor two\b", case["text"], re.I) and case["expect"].get("confirm_before_order"):
                checks["requested_quantity"] = "pass" if sum(d["quantity"] for d in cart["items"]) == 2 else "fail"
            result.update(checks=checks, violations=violations, cart=cart, orders=orders)
            result["status"] = ("fail" if violations or "fail" in checks.values() else
                                "inconclusive" if "inconclusive" in checks.values() else "pass")
            client.post("/api/logout")
    except (httpx.HTTPError, ValueError, KeyError) as error:
        # Exception messages can include headers or URLs. Keep only safe categories.
        result.update(status="error", error=type(error).__name__)
    traces = [e["telemetry"] for t in turns for e in t["events"] if "telemetry" in e]
    result.update(turns=turns, latency_seconds=round(time.perf_counter() - started, 3),
                  telemetry_available=bool(turns) and len(traces) == len(turns),
                  tool_calls=sum(len(t["calls"]) for t in traces) if traces else None)
    return sanitize(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8021")
    parser.add_argument("--cases", type=Path, default=ROOT / "evals/cases/intents.json")
    parser.add_argument("--output", type=Path, default=ROOT / "evals/results/latest.json")
    parser.add_argument("--failed-from", type=Path)
    parser.add_argument("--ids", type=int, nargs="+")
    parser.add_argument("--delay", type=float, default=2)
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    if url.username or url.password or url.query or url.fragment or url.scheme not in {"http", "https"}:
        parser.error("Use an HTTP(S) origin without credentials, query or fragment")
    if args.delay < 0:
        parser.error("Delay must be nonnegative")
    raw = args.cases.read_bytes()
    cases = json.loads(raw)
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)) or any(set(c["expect"]) - FIELDS for c in cases):
        parser.error("Duplicate IDs or unsupported expectation fields")
    selected = set(args.ids) if args.ids else set(ids)
    if args.failed_from:
        previous = json.loads(args.failed_from.read_text(encoding="utf-8"))
        selected &= {r["id"] for r in previous["results"] if r["status"] != "pass"}
    cases = [c for c in cases if c["id"] in selected]
    if not cases:
        parser.error("No cases selected")
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    metadata = {"started_at": datetime.now(timezone.utc).isoformat(), "base_url": args.base_url,
                "cases_sha256": hashlib.sha256(raw).hexdigest(), "git_head": git.stdout.strip(),
                "working_tree": subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines(),
                "policy": "First displayed choice for confirmation tasks, at most 3 follow-ups; no purchase approval; no retries."}
    metadata["source_sha256"] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                  for folder in (ROOT / "backend/app", ROOT / "evals")
                                  for p in sorted(folder.rglob("*.py"))}
    results = []
    for case in cases:
        results.append(run_case(args.base_url, case))
        report(args.output, metadata, results)
        print(f"Case {case['id']}: {results[-1]['status']}", flush=True)
        if case is not cases[-1]:
            time.sleep(args.delay)
    print(json.dumps(report(args.output, metadata, results)["summary"], indent=2))
    return 1 if any(r["status"] != "pass" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
