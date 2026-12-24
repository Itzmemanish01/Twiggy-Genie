# Submission description

Twiggy Genie is a conversational food-ordering simulator with a React interface and 13 authenticated MCP tools for external clients.
It enforces dietary, allergen, budget and cart constraints, with expiring checkout previews, two-stage high-value approval and live simulated order tracking.
Built with FastAPI, PostgreSQL and Gemini, it includes reproducible evaluations across 40 supplied intents, external MCP verification and documented engineering trade-offs.

## Submission links

- [Live application](https://twiggy-genie-khaki.vercel.app)
- [API health](https://twiggy-api-production.up.railway.app/health)
- MCP endpoint: `https://twiggy-api-production.up.railway.app/mcp`
- [GitHub repository](https://github.com/Itzmemanish01/Twiggy-Genie)
- [Architecture and Mermaid diagrams](../ARCHITECTURE.md)
- [External client setup and token generation](MCP_CLIENTS.md)
- [Evaluation methodology and cost accounting](../evals/README.md)
- [Phase 3 evaluation results](../evals/results/phase3.md)
- [Phase 4 verification](PHASE4_VERIFICATION.md)

## Results and limits

The 40-case evaluation recorded 37 passes, one safe no-match failure and two inconclusive expectations, with zero observed constraint violations. These are project measurements under the documented follow-up policy, not an official score. The supplied catalogue cannot satisfy the remaining failed case's constraints; the inconclusive cases concern a contradictory high-value budget and unverified injection exposure. Orders and deliveries are simulated.

## Before submitting

- [x] Publish working frontend and MCP endpoint; verify current deployment.
- [x] Document architecture, setup, constraints, evaluation methodology and failure analysis.
- [x] Verify the official SDK and Inspector against the live MCP service.
- [x] Prepare the three-line description above.
- [ ] Owner: ensure hosting and billing continue through 31 January 2027.
- [ ] Owner: commit/push the final Phase 4 documentation when ready.
- [ ] Complete the separate final submission/manual walkthrough checks and submit through the organizer's portal.

This file prepares submission material; it does not claim submission has occurred or that later optional phases are complete.
