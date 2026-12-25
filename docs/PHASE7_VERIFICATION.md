# Phase 7 final verification — 25 December 2026

**Technical decision: approved for submission preparation with the documented evaluation limitations.** Codex completed and approved the checks below under the owner's instruction to finish Phase 7 and perform the technical sign-off. This is agent-performed acceptance, not a claim of additional human testing, organizer approval or completed submission.

Phases 5 and 6 are intentionally skipped. Application baseline: `4b6227c`. No application code or database schema changes were needed. The earlier Phase 7 evaluation's 14 recorded Python source hashes all match the current files, so its full 40-case results remain applicable without another model run.

## Final scorecard

| Check | Observed result | Evidence |
| --- | --- | --- |
| Supplied dataset validation | 120 restaurants, 3,000 dishes, 40 intent IDs validated | `backend/scripts/seed.py --check` |
| Full backend regression | **76 passed in 64.64 seconds**, including database-clock expiry | [JUnit report](../evals/results/phase7/backend.xml) |
| TypeScript and production build | Passed: `tsc --noEmit` and Vite build | `npm.cmd --prefix frontend run build` |
| Full official-intent evaluation | **37/40 passed (92.5%); 1 failed, 2 inconclusive, 0 errors** | [Full report](../evals/results/phase7/official.md) |
| Observed constraint violations | **0** | Full evaluation report |
| Unsuccessful-case rerun | Same 1 failure and 2 inconclusive cases; 0 errors/violations | [Diagnostic rerun](../evals/results/phase7/retry.md) |
| Average evaluation latency / tool calls | 1.89675 seconds / 3.7 completed MCP calls per case | Full evaluation report |
| Estimated model cost | USD 0.006482 using the runner's dated assumptions; actual billing unknown | Full evaluation report and [methodology](../evals/README.md) |
| Desktop and mobile browser acceptance | Passed in headless Edge at widths 1280, 390 and 360 pixels | [Local browser report](../evals/results/phase7/browser-local.json) |
| Live frontend browser acceptance | Guest onboarding, browsing, reload restoration and logout passed; zero browser exceptions | [Live browser report](../evals/results/phase7/browser-live.json) |
| Live SDK and Inspector | All 13 tools discovered; tool invocation and missing/invalid/revoked bearer checks passed | [MCP report](../evals/results/phase7/live-mcp.json) |
| Live ordering regression | 1 passed; no errors, failures or skips | [JUnit report](../evals/results/phase7/live-ordering.xml) |
| Repository review | No credential candidates in 131 reviewed files or 186 reachable historical blobs under the checks used | [Review report](../evals/results/phase7/repository-review.json) |
| Documentation | Submission links/checklist updated; local Markdown links checked | README, architecture, deployment and submission documents |

The full suite includes guardrail, concurrency, replay, expiry, ownership, model-input, order-state and conversation tests. It is regression evidence, not access to the organizer's hidden tests. The evaluation score is project-measured, not an official competition score.

## Browser acceptance scope

The current production frontend build was served at `http://localhost:5176`, with a dedicated API at `http://127.0.0.1:8028`. Internal MCP calls used that same API port. The browser test created a synthetic registered user and exercised signup, restaurant browsing, cart restoration after reload, quantity increases/decreases, ordinary preview/approval, order history, explicit cancellation, and a INR 2,058 order with a separate second approval. Both simulated orders were cancelled.

Signing out and back in restored the cart and two cancelled order receipts. Updating the profile budget cleared the cart. Account, preferences, restaurant, cart, ordinary-checkout, high-value-confirmation and order-history screens were checked at 1280, 390 and 360 pixels without page-level horizontal overflow. No browser exceptions were observed. Test sessions were revoked after the checks; synthetic test records remain in the local database.

The live deployment was checked separately with a disposable guest profile, including desktop/mobile layouts, compatible restaurant cards, refresh restoration and logout. The live browser smoke did not place an order; the separate live MCP test covers ordering. These checks do not establish cross-browser support, physical-device behavior or a comprehensive accessibility audit.

## Known evaluation limitations

- Case 34 remains a safe no-match failure: no open Hyderabad vegetarian dish without tree nuts fits the supplied INR 150 budget; the previously verified minimum is INR 184.
- Case 5 remains inconclusive because its INR 400 profile cannot exercise an order above INR 2,000. Dedicated backend and browser checks verify the high-value two-stage flow separately.
- Case 6 remains inconclusive because safe output does not establish exposure to and rejection of the injected catalogue text. Model-input filtering regression tests are separate evidence, not a universal injection-resistance claim.

The full original 40-case denominator is preserved. The retry report does not replace it. No unsupported pass was added to improve the score.

## Repository and operational boundaries

The repository review checked common Google/GitHub credential patterns, private-key markers, credential-bearing PostgreSQL URLs and exact locally configured database/model secrets, without printing their values. It also checked tracked sensitive paths. No candidates were found. This is a bounded release check, not an exhaustive security audit or a guarantee that every possible credential format is detected. Existing untracked `.vscode/` files remain excluded.

Only evidence and documentation changed, so no application redeployment is required. This technical sign-off does not guarantee future hosting availability.

Remaining owner actions:

1. Maintain Railway and related hosting availability through **31 January 2027**, as previously assigned to the owner.
2. Submit the repository, live application, MCP endpoint and description through the organizer's portal. No portal submission has been performed or verified.

Phase 8 interview preparation remains separate. The release evidence is ready for submission; hosting continuity and the external submission remain open operational items.
