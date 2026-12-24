# Phase 4 verification — 24 December 2026

Application baseline: `e8bdb9b357997c461a94645dab3b19f4d3d4b906`. Phase 4 adds documentation and an external verification script; it does not change application behavior. No commit, push or redeployment was performed for these changes. Existing `.vscode/` files are unrelated and preserved.

## Scope and completion

| Handover item | Result | Evidence |
| --- | --- | --- |
| MCP Inspector integration | Complete | Inspector 2.20.0 CLI connected to production, discovered all 13 tools and invoked `view_cart` |
| External client verification | Complete | Official Python MCP SDK 1.30.0 initialized protocol `2025-11-25`; discovery, authentication and ordering regressions passed |
| README completion | Complete | Corrected implemented structure/data model, session lifetime, client setup, testing and release links |
| ARCHITECTURE.md | Complete | System, authentication, agent, search, constraints, transactions, streaming, evaluation and limitations |
| Mermaid diagrams | Complete | System flow, agent flow, database relationships and checkout sequence |
| Deployment verification | Complete | Live frontend/assets, authenticated production MCP, ordering/cancellation and frontend browser smoke |
| Hosting continuity | Owner-managed | User requested “leave railway i'll handle it do the rest”; current trial does not cover 31 January |
| Submission description | Complete | Three-line description and submission checklist in `SUBMISSION.md` |

## Executed checks

| Check | Result |
| --- | --- |
| Full backend suite against local API on port 8026, `LOCAL_EXPIRY_TEST=1` | **76 passed in 70.52 seconds** |
| Frontend `tsc --noEmit` and Vite production build | Passed |
| Official Python MCP ordering test against production | **1 passed in 14.33 seconds** |
| `backend/scripts/verify_mcp.py` against production | Passed; [sanitized machine-readable evidence](phase4-mcp-verification.json) |
| Production frontend and referenced JS/CSS assets | HTTP 200 |
| Live browser smoke (headless Edge) | Guest onboarding, 18 restaurant cards, session restoration after reload, 390-pixel viewport without horizontal overflow, logout; zero browser exceptions |
| Documentation checks | Local Markdown file links resolve; four Mermaid source diagrams; `git diff --check` passed |

The production ordering test covers fresh-user isolation, diet/allergen rejection, failed-edit rollback, stale preview rejection, high-value approval, replay rejection, cancellation and order history. The separate verifier checks missing, invalid and revoked bearer rejection, initializes the official SDK, validates discovery and runs Inspector `tools/list` plus `tools/call`. Its temporary config is removed and its guest session is revoked. Credentials and user/order identifiers are not included in the saved evidence.

The full local suite includes the database-clock preview-expiration test rather than skipping it. These checks create test users and simulated orders; they are not real purchases. No new 40-case Gemini evaluation was needed for documentation-only changes; existing [Phase 3 results](../evals/results/phase3.md) remain separately dated evidence.

The initial browser harness used incorrect CSS/accessibility selectors for cards and the profile button; it was corrected and the complete smoke check rerun successfully. This was a test-harness issue and required no application change. The browser smoke did not place an order; the separate MCP ordering test covered checkout.

## Deployment and hosting observations

Production backend deployment `86f17ba7-2a63-463f-863b-bc0b97917828` was online in Singapore during the review. Health plus an authenticated MCP call established both process and database availability. A health response alone would not establish database connectivity.

A read-only Railway check reported a trial, 28 days remaining, USD 5 credit balance and no subscription. That does not cover the required 31 January 2027 hosting date. The owner has taken responsibility for this item; no billing or hosting configuration was changed. See [the continuity runbook](DEPLOYMENT.md#hosting-through-31-january-2027).

## Boundaries

Inspector CLI interoperability is verified; a manual Inspector GUI session and VS Code assistant integration are not certified. The service supports custom bearer headers, not an OAuth connector flow. Current deployment checks do not guarantee future uptime. Manual final acceptance, organizer submission and the owner’s commit/push remain separate from this Phase 4 work.
