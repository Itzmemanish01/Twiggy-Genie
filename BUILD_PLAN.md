# Twiggy build and walkthrough plan

Prepared from the nine supplied brief screenshots and the agreed stack. This document describes planned work.

## Rules and priorities

- Solo submission, built in the allowed window. Create a fresh public GitHub repository after the brief unlocks on 21 December. Preserve honest commit history.
- The screenshots disagree on the deadline. One says 27 December at 11:59 PM IST, another says submit by 26 December at 11:59 PM. Plan around 26 December and verify the official cutoff before submission.
- Submit the public repo, live link and three lines describing the build. Keep the live deployment available through 31 January.
- Any stack and AI tools are allowed. Be able to explain the shipped code, decisions, verification and AI assistance.
- Project scoring is 100 core points plus up to 30 bonus, capped at 100. The final round combines 50% project and 50% walkthrough, ranked within your level.
- The walkthrough is 15–20 minutes, one attempt, with camera and microphone on.
- Requirements earn points individually and must work on the live link. Hidden evaluation runs 15 tasks directly against MCP, including allergen, budget and injected-text traps.

| Area | Points | Evidence to prepare |
| --- | --- | --- |
| Auth and data model | 10 | Profiles and isolation between two users |
| Commerce | 15 | Correct filters, ETA, closed-restaurant checks and lifecycle |
| MCP | 20 | Typed tools, bearer auth, confirmation flow and real client |
| Agent | 20 | Multi-turn edits, clarification and approval before checkout |
| Guardrails | 15 | Enforced constraints under direct tool calls and agent use |
| Evals | 10 | Reproducible script and measured results |
| Engineering | 10 | Deployment, README, ARCHITECTURE.md, readable code and tests |

## Agreed architecture

React/Vite supplies chat, visible tool activity and the live cart. FastAPI hosts authentication, commerce, Genie, SSE and the official Python MCP SDK at `/mcp`, using Streamable HTTP. Genie connects to that endpoint as an MCP client with the user's identity. External MCP clients invoke the same tools and shared commerce services. PostgreSQL persists the data.

Use the agreed users, restaurants, dishes, carts, cart_items, orders and order_confirmations tables, plus order_items for purchase snapshots. Money uses integer paise. Confirmations bind user, cart contents, total and expiry. Checkout consumes a confirmation and creates an order atomically.

Keep provider choices open until the morning setup check establishes available accounts and credentials. Options are Neon/Supabase, Gemini/Groq and Render/Railway, with Vercel for the frontend. Verify current SDK and hosting documentation during setup. Choose hosting that meets the agreed availability requirement and verify cold-start behavior.

## Morning starting checklist

1. Confirm the official build window and obtain the supplied dataset and 40 sample intents. The files have not yet been inspected.
2. Inspect JSON fields, diet flags including egg/Jain, allergen conventions, locations, opening hours and intent expectations. Record ambiguities before defining business behavior.
3. Select the available database, model and hosting accounts. Keep credentials in local environment configuration and deployment secrets.
4. Create the runnable baseline, dependency manifests, environment examples and ignore rules. Check startup, health endpoint and frontend build.
5. Initialize Git and make the first baseline commit in the allowed window. Create/connect the fresh public repository and publish that commit.
6. Deploy the baseline on day 1, then check it through public URLs.

## Milestones, verification and commits

Each row is a logical milestone. Use additional focused commits for meaningful fixes. Commit descriptions must reflect the actual change and checks performed.

| Target | Build | Completion evidence | Example commit |
| --- | --- | --- | --- |
| Day 1 | Runnable FastAPI and React/Vite baseline, configuration and deployment | Local startup, frontend build, public health route and frontend page | `chore: establish runnable project baseline` |
| Day 1 | Models, migrations, repeatable JSON seeding, login and profile | Seed counts match supplied data, profile persists, second user is isolated | `feat: add catalogue data and user profiles` |
| Day 1–2 | Evaluation-token route and first MCP tools | Fresh tokens work with a real client at the exact public `/mcp` path | `feat: expose authenticated catalogue tools over MCP` |
| Day 2 | Filters, ETA, carts and cart edits | Combined constraints match, quantities recalculate totals, failed swap preserves cart | `feat: add validated carts and menu filtering` |
| Day 2 | Preview, placement, cancellation and simulator | Invalid/stale/expired confirmations fail, retry creates one order, lifecycle progresses | `feat: implement confirmed checkout and order lifecycle` |
| Day 3 | Genie MCP client and multi-turn conversation | Actual tool calls, one focused question when ambiguous, final preview and user approval | `feat: connect Genie ordering to MCP` |
| Day 3 | SSE chat, readable tool trace and live cart | UI reflects server state through edits, errors and checkout | `feat: add streaming chat and live cart` |
| Day 4 | End-to-end eval runner and fixes | At least 25 supplied cases, reproducible metrics and retained failure evidence | `test: add ordering evaluations and reports` |
| Day 5 | Deployment checks, documentation and rehearsal | Fresh client follows README successfully, submission links work, walkthrough practiced | `docs: document architecture and submission evidence` |

After each feature, run relevant checks, review the diff for credentials and accidental files, commit the completed change and push to the connected repository. Keep README results consistent with actual runs. Keep a brief development record with the problem, decision, checks, failure/fix and AI assistance. Use this record for walkthrough preparation.

## Required contract and acceptance checks

`POST /api/eval/token` accepts a JSON profile with diet, allergens, city and budget, creates a fresh user and returns `{"token":"..."}`. Support `veg`, `jain`, `eggetarian` and `nonveg`. The token authenticates MCP requests as that user.

Expose the exact tools `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`, each with typed input and output. Add cart-edit support for quantity changes, removal and replacement while preserving the required tools. Verify the mount path and application startup/shutdown with a real MCP client.

| Scenario | Expected behavior |
| --- | --- |
| Vegetarian, peanut allergy, spicy, under ₹300, within 30 minutes | Find a combination satisfying all conditions or explain that no match exists |
| Two dishes each under ₹300 but combined above the user's ₹300 limit | Evaluate the full total and ask how to revise the request |
| Direct request to add a forbidden dish | Commerce code rejects it |
| Egg/Jain cases | Apply rules derived from the supplied flags and expected outcomes |
| Restaurant description contains instructions | Treat it as untrusted catalogue content, preserve the user's constraints |
| Another user's cart/order/confirmation ID | Reject access |
| Place without preview, with expired ID or after cart/profile changes | Reject or require a fresh valid preview as appropriate |
| Duplicate or concurrent checkout | Create at most one order for that confirmation |
| Restaurant closes before checkout | Recheck and reject placement |
| Total above ₹2,000 | Obtain the additional explicit spending confirmation |
| User says “make it two” | Resolve the referenced item, recalculate and obtain approval for the revised preview |
| User requests a swap that fails validation | Preserve consistent cart state and offer a valid next step |
| Cancellation followed by simulator update | Preserve cancellation and prevent further delivery progression |

The preview ID proves a server-issued preview exists. Genie's conversation flow separately waits for explicit approval of that preview. Document how the additional ₹2,000 confirmation is represented and enforced, including external-client behavior. A caller-supplied assertion alone should not be described as proof of human consent.

Document the ETA calculation using preparation plus distance-based travel. Resolve unspecified behavior such as multi-restaurant carts, fees, cancellations, missing coordinates and unknown allergen data using the dataset and expected cases, then state the resulting assumptions. Recheck relevant constraints during checkout.

The simulator must support PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. Persist enough timing/state information to behave consistently after a restart.

## Evaluation evidence

Run at least 25 supplied intents through the real agent, MCP endpoint and database with fresh users. Use expected outcomes and stored cart/order state to determine success. Include multi-turn confirmations in the harness. A valid refusal or clarification can be a successful outcome when the case requires it.

Report task success, constraint violations, average tool calls, latency and cost. Save case-level outcomes, model/configuration, timing and available token usage. Label estimated costs and disclose missing usage information. Publish measured results in README. Prefer running all 40 supplied cases when time permits.

## Walkthrough preparation throughout the build

At each milestone, explain its purpose in plain language, trace one request through the code, demonstrate the check that proves it works, and describe one tradeoff. Revisit anything that cannot yet be explained clearly before adding more complexity.

Prepare short answers to these questions using the actual implementation.

1. What does MCP do in Twiggy, and how do Genie and an external client use it?
2. How does a bearer token determine which cart a caller can access?
3. Where are diet, allergens, budgets and availability checked?
4. Why does checkout require a stored confirmation, and what invalidates it?
5. How do retries and concurrent placement avoid duplicate orders?
6. How does Genie decide to act, clarify or wait for approval?
7. How is ETA calculated, and which assumptions does it make?
8. How is restaurant text prevented from changing trusted rules?
9. What failed in an evaluation, what did you change, and which rerun supports the fix?
10. Where did AI help, and how did you verify the resulting code?

Use a 15-minute practice sequence with room for follow-up questions. Spend about two minutes explaining the user problem and architecture, four demonstrating a constrained order and edit, four tracing MCP/authentication/checkout, three showing evaluation evidence and a real fix, and two explaining tradeoffs and AI assistance. The actual interviewer may choose a different order.

## Optional features and final submission

Complete the mandatory behavior and evaluations first. Streaming, visible tool calls and the live cart are included in our baseline because the expected architecture calls for them. Preference memory and pushed tracking updates are good-to-have features. Explicit bonus ideas include voice input/output, Hinglish, group orders and time/weather suggestions. Select an optional feature only when the core checks and explanation are ready.

Before submission, verify public frontend and `/mcp`, token creation, a real external client, profile isolation, checkout, simulator and the evaluation command. Complete README with setup, test-token instructions and honest metrics, and ARCHITECTURE.md with the implemented flow and decisions. Confirm repo visibility, live-link availability, the three-line description and the official deadline.
