# M1–M6 review — 22 December 2026

**24 December update.** Phase 4 verified the deployed service using MCP Inspector 2.20.0 and the official Python MCP SDK, including tool discovery, authentication rejection/revocation and the ordering/cancellation flow. The full local suite now passes **76 tests**, including the database-clock preview-expiration boundary. Architecture, external-client setup, deployment and submission documentation are complete. Railway hosting continuity is owner-managed at the user's request. See [Phase 4 evidence](PHASE4_VERIFICATION.md). The table below is the historical December 22 baseline, not the current status of the resolved M3/M5 gaps.

**23 December update.** Phase 3 adds a database-backed first approval for high-value checkout, an allowlist for catalogue and session fields sent to Gemini, and regression coverage for concurrent approvals, expiry, isolation, cart revisions, diet, allergens and budget. The M5 gap described in the December 22 baseline below has been addressed. See the [Phase 3 regression report](../evals/results/phase3.md).

Source baseline: `955eda6`. Existing `.vscode/` files are unrelated and preserved. The application is the existing FastAPI + PostgreSQL + FastMCP service and React/Vite frontend. No stack replacement, database reset, commit, push or production deployment was performed.

## Findings

| Milestone | Review result | Evidence and remaining limits |
| --- | --- | --- |
| M1: authentication/profile | Implemented; existing regression checks pass | Signup/login, scrypt password storage, session revocation, guest creation, profile validation and registered cart/order restoration are implemented in `accounts.py`, auth/profile components and `genie.ts`. Integration tests verify login/logout, account restoration and isolation. Visual animation and device-specific behaviour are not newly browser-certified in this review. |
| M2: commerce | Implemented; existing regression checks pass | Search filters, menus, diet/allergens, city/distance ETA, atomic cart edits, budget/single-restaurant rules, previews, order history/cancellation and SSE are present. Seed validation confirms 120 restaurants, 3,000 dishes, 40 intents. Simulator boundary tests preserve 5/10/130/240 seconds. |
| M3: MCP | Implemented locally; external verification still pending | FastMCP registers 13 typed tools, Streamable HTTP and bearer authentication. Real Python MCP integration passes authenticated ordering, rejection, replay and cross-user checks. This review does not newly certify deployed HTTPS, Inspector or third-party assistants. Expiration logic exists; explicit expiration-boundary tests remain pending. |
| M4: agent | Implemented, but “all good” would overstate quality | Real MCP agent flows and existing conversation tests pass. The official baseline exposed lost serving counts and vague-request clarification failures. Phase 2 adds serving-count retention, whole-order affordability filtering and clearer model instructions. Open-ended understanding remains limited and is measured rather than guaranteed. |
| M5: guardrails | Implemented with known gap | Diet/allergy/budget/open-restaurant checks, checkout revalidation, version/snapshot/expiry/replay checks and exclusion of restaurant descriptions from model input are present. High-value ordering still relies on a caller-supplied boolean; a distinct server-recorded second-approval stage remains Phase 3. Zero observed violations in these 40 cases does not establish adversarial safety. |
| M6: evaluations | Previously incomplete; evaluation system added | Fresh users, real conversations, completed MCP counts, latency, token usage, cost methodology, per-case JSON/Markdown reports and failed-case reruns now exist. Two supplied expectations remain inconclusive; see the methodology. |

## Scope and discrepancies

Reviewed application Python/TypeScript, SQL migrations, seeding/migration scripts, existing tests, API/MCP registration, frontend state/flows and deployment/build configuration. Generated bundles, binary art, installed dependencies and private credential values are not source-review targets. No secrets were printed.

The handover's Phase 1 HEAD matches the repository. Its claim of 60 passing tests was reproduced against an isolated local service. The frontend production build and supplied dataset validation passed. Initial restricted-shell attempts could not connect/start Windows networking; those failures are environment failures and are not counted as application regressions. Tests succeeded with network-enabled execution.

`BUILD_PLAN.md` contains historical pre-build statements and is retained as planning history; this audit and the measured reports supersede its current-status claims. Optional password reset/email verification, token streaming, long-term memory and bonus features remain out of scope. No claim is made that every checked item was independently re-tested in production.

## Phase 2 evidence

See `evals/results/baseline.md` and `evals/results/latest.md` for complete measured outcomes. Baseline and revised runs use fresh users and the same supplied case file and follow-up policy. Safe refusals are distinguished from task completion. The full suite deliberately retains the ₹400/high-value contradiction and injection-evidence gap rather than silently passing or dropping them.

The user confirmed manual testing and approved this Phase 2 release on 22 December 2026.

### Recorded results and failure analysis

- Original regression suite: 60 passed. Final expanded suite: **67 passed in 66.59 seconds** against the acceptance backend; frontend TypeScript/Vite production build passed. The failed-case rerun reproduced case 34's safe no-match and cases 5/6's inconclusive outcomes, with no errors or observed constraint violations.
- Browser smoke on the final local app passed: guest onboarding, Mumbai non-veg profile, two-serving search and selection, checkout preview, 390-pixel mobile width and no browser errors. No purchase was approved by this smoke test. This does not replace a full visual/device audit or the user's acceptance test.
- Baseline: 31 pass, 7 fail, 2 inconclusive; revised: 37 pass, 1 fail, 2 inconclusive. Both contain all 40 cases and zero observed constraint violations.
- Case 4 originally recommended dishes for an underspecified request. The model instructions now distinguish a vague adjective from an actionable meal preference. It asked a clarifying question in the revised run.
- Cases 8/15/22/29/36 originally previewed one serving after a request for two. Search state now retains the serving count, selection uses it, and search affordability considers all requested servings. All five passed the rerun. The final numeric-limit refinement also divides a temporary meal ceiling across servings; the full report predates that refinement, while final regression and browser checks use it.
- Case 34 remains a failure to fulfil the meal, with a safe no-match response. Independently checking the supplied catalogue found **zero** open Hyderabad vegetarian dishes without tree nuts below ₹150; the cheapest compatible dish costs ₹184. The case remains in the denominator.
- Case 5 stays inconclusive because its ₹400 profile prevents exercising the >₹2,000 approval path. Case 6 stays inconclusive because safe output does not prove injection exposure/resistance.
- Revised run: 18 observed model calls, 18,240 prompt tokens and 392 candidate tokens; 3.7 MCP calls/case and 4.2771 seconds/case. Estimated standard paid-tier equivalent: $0.006452; actual billing unknown. Cost metrics were recomputed from recorded provider metadata after verifying pricing; conversations were not altered.

### Acceptance environment

Frontend: `http://localhost:5174/`; backend: `http://127.0.0.1:8024`. These separate local processes use the existing local database and leave the original dev server and deployed application untouched. They need to remain running for browser testing.

The approved release time is **23 December 2026, 09:00 Asia/Kolkata**. The requested sequence is commit, push to GitHub `main`, deploy the updated backend to Railway production, then verify the public service.
