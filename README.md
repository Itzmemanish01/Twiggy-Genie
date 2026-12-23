# Twiggy Genie

Twiggy Genie is a food-ordering assistant for the AccioJob hackathon. It uses FastAPI, the official Python MCP SDK with Streamable HTTP at `/mcp`, PostgreSQL, and a React/Vite frontend. Genie runs inside the backend and connects to `/mcp` as an authenticated MCP client. Chat responses, tool activity and order status updates stream to the frontend over SSE.

## Live demo

[Open Twiggy Genie](https://twiggy-genie-khaki.vercel.app) · [API health](https://twiggy-api-production.up.railway.app/health)

Orders and deliveries are simulated. Use demo details. **Sign up** with a name, email and password, then choose a delivery address and food preferences. **Sign in** to return to your cart and orders, or **Continue as guest** to try the app without registering. Browse restaurants or chat with Genie, add a dish, review the cart, then explicitly confirm the order. Check **My Orders** for updates.

Open **Profile** to edit your name, address, budget, diet and excluded allergens. Saving preferences clears the current cart and chat. Signing out revokes the current session. Registered accounts keep their preferences, cart and order history between sign-ins. Guest access ends on sign-out or when the tab closes.

### Connect an MCP client

Use Streamable HTTP at `https://twiggy-api-production.up.railway.app/mcp`. Generate a fresh test profile in PowerShell with

```powershell
$base = "https://twiggy-api-production.up.railway.app"
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body '{"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500}'
```

Use the value of `$session.token` as the client's bearer token. The HTTP header is `Authorization: Bearer <token>`. Each call to the test endpoint creates a separate user. Keep the token private and reuse it throughout an ordering task.

### Deployment

The Vite frontend runs on Vercel with `frontend/` as its root. Its production build needs `VITE_API_URL=https://twiggy-api-production.up.railway.app`. Only public values belong in Vite variables.

The FastAPI service runs from the root Dockerfile on Railway. It listens on the assigned `PORT`. Genie calls its own MCP endpoint over loopback on that same port. Set `FRONTEND_ORIGIN` to the exact HTTPS frontend origin, `MCP_PUBLIC_HOST` to the backend hostname without the scheme, and keep `DATABASE_URL` and `GEMINI_API_KEY` in the service's private variables. The app and Neon PostgreSQL database run in Singapore.

Before the first deploy to a new database, run the migration and catalogue scripts below with the target database URL set in the shell. Run migrations again for schema changes. The raw dataset, evaluation cases and local environment files stay outside the deployment image. The current deployment uses the providers' CLIs. A GitHub push alone does not publish a new version.

For subsequent releases from the linked project root, use `railway up --service twiggy-api --environment production` and `vercel deploy --cwd frontend --prod`. Verify the public links and the authenticated MCP flow after each rollout.

The local ordering demo supports registered accounts and guest profiles, streamed chat events and an authenticated MCP client. Search for “dosa under 400”, select a dish, type “make it two”, then preview and approve. Set a budget of ₹1,000 for that example.

## High-value checkout

For orders above ₹2,000, call `place_order` with the preview ID after the user approves the cart. The server records that first approval and returns an additional-confirmation prompt. Show the user the total again. After their second approval, call `place_order` with the same ID and `confirm_high_value=true`. Both steps require a current preview for the same user and cart. A cart edit or expiration requires a fresh preview. MCP clients are responsible for collecting each human response. The web app handles both prompts.

Apply `006_high_value_approval.sql` before starting the updated API against an existing database. Existing previews start with the first approval pending. To run the database-clock expiration test, set `LOCAL_EXPIRY_TEST=1` while testing an API backed by the same local PostgreSQL instance configured in `backend/.env`. The test expires only its own preview.

## Official agent evaluations

The real 40-intent runner, methodology and commands are documented in [evals/README.md](evals/README.md). See the [baseline report](evals/results/baseline.md), [Phase 2 report](evals/results/latest.md), [Phase 3 report](evals/results/phase3.md) and [M1–M6 audit](docs/MILESTONE_AUDIT.md).

Local runs on 22 December 2026 improved from **31/40 to 37/40 passed** after fixing clarification and serving-count retention. The revised run had one safe no-match failure, two inconclusive expectations and zero observed constraint violations. It averaged 3.7 MCP calls and 4.28 seconds per case. These are results under the documented follow-up policy, not an official hackathon score or a guarantee of arbitrary request handling.

## Local setup on Windows

From the project root, use Python 3.12 and Node.js with npm. In the first PowerShell terminal run

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Skip the copy if you already have a local environment file. Set DATABASE_URL to a running PostgreSQL database, follow the import instructions below and then run

```powershell
backend/.venv/Scripts/python.exe backend/scripts/migrate.py
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload
```

In a second terminal from the same project root run

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

Open http://localhost:5173. FastAPI serves http://127.0.0.1:8000/health and Streamable HTTP at http://127.0.0.1:8000/mcp. To check the frontend build run `npm.cmd --prefix frontend run build`.

Without GEMINI_API_KEY the demo uses keyword searches and explicit cart commands. With a key, Gemini can search, ask for clarification or propose an edit based on the current cart and recent options. GEMINI_MODEL defaults to `gemini-3.5-flash-lite`. Restart the API after editing the environment. MCP_URL defaults to http://127.0.0.1:8000/mcp.

## Conversational ordering

Try “something under 500”, “add the second one”, “make it two”, “show my cart” and “checkout”. The review screen requires explicit approval. “Remove the dosa” can refer to a dish in the cart. If several match, choose a numbered option or say “never mind”.

The backend stores the last displayed options, most recently edited dish and pending clarification with the session. “Cheapest” refers to the displayed options. “Find something similar but cheaper” compares prices within the same cuisine. “Swap the paneer for something less spicy” checks the restaurant’s menu and offers strictly milder replacements that fit the budget. Choosing a replacement keeps the original quantity. A failed replacement rolls back in the database.

The model only proposes an action. The server resolves it against actual dishes and asks the user to select a proposed edit. Explicit commands can edit the cart directly. The agent performs commerce operations through authenticated MCP calls. The model cannot issue a purchase. A change invalidates the previous preview. For multiple edits in one message, Genie asks which to handle first.

For focused checks, start the local API and run `backend/.venv/Scripts/python.exe -m pytest backend/tests/unit/test_actions.py backend/tests/integration/test_conversation.py`.

Request a fresh token with `POST /api/eval/token` using `{"city":"Bengaluru","diet":"veg","budget":1000,"allergens":["peanut"]}`. Use the returned token as `Authorization: Bearer <token>`. With the API running, run `backend/.venv/Scripts/python.exe -m pytest backend/tests` against a local test database. Tests create users and simulated orders.

## Change preferences in chat

Restaurants and Chat with Genie use the same profile. Pick **Change my preferences** in chat or type a request.

| Message | Result |
| --- | --- |
| “Change my diet” then “Jain” | Genie asks one question and saves the answer. |
| “Change my city to Delhi and my budget to 600” | Updates both defaults and refreshes the menu. |
| “Something under ₹300” | Filters this search without changing the saved budget. |
| “I’m allergic to peanuts” | Adds an exclusion. Review removals in **Edit preferences**. |

Explicit edits go through the authenticated `update_preferences` MCP tool. The server locks the cart, saves the changes, resets old search filters and invalidates checkout previews together. It removes incompatible items and clears the cart if the remaining total exceeds the new budget. The chat reports removals and retains the conversation. Saving the full preferences form starts a fresh cart and chat. Both paths keep past orders.

## My Orders

Choose a profile and place an order from Restaurants or Chat with Genie. Open **My Orders** to see active deliveries, itemised receipts and past orders. The demo saves its bearer token in the current tab's session storage. Reloading that tab restores your profile, cart and order history. A fresh evaluation token always represents a separate user.

The countdown and status updates use the same server clock. The demo takes four minutes from checkout. Menu estimates still use preparation time and distance.

| Elapsed time | Status | Can cancel |
| --- | --- | --- |
| 0–4 seconds | PLACED | Yes |
| 5–9 seconds | ACCEPTED | Yes |
| 10 seconds to 2 minutes 9 seconds | PREPARING | Yes |
| 2 minutes 10 seconds to 3 minutes 59 seconds | OUT_FOR_DELIVERY | No |
| 4 minutes onwards | DELIVERED | No |

The `list_orders` MCP tool and `POST /api/list_orders` return only the authenticated user's orders, newest first. The browser uses `GET /api/orders/events` with a bearer header to receive an initial snapshot and subsequent status changes. One stream feeds both My Orders and the chat. It closes when no active deliveries remain. The app reconnects after checkout and when you reopen My Orders. Cancellation uses the `cancel_order` MCP tool. The server checks ownership and dispatch time under a database row lock.

## Catalogue observations and baseline assumptions

The supplied v1 data includes 430 dishes with zero spice, nine closed restaurants, eight descriptions with appended instructions and 882 repeated name entries within menus. Tools omit descriptions and identify items by ID. The 40 cases use 13 distinct request texts. “Spice House 7” has no exact match in v1.

The simulator uses is_open as the availability flag. Missing coordinates default to the mean restaurant location in the city. ETA adds three minutes per kilometre to preparation time. A cart uses one restaurant and the profile budget is a hard limit. A five-minute preview captures the complete cart snapshot and version. Orders store the purchased items in that snapshot. The simulator accepts orders at 5 seconds, begins preparation at 10 seconds, dispatches at 2 minutes 10 seconds and delivers at 4 minutes after placement. Cancellation is available until dispatch.

## Load the Twiggy v1 catalogue

Extract `restaurants.json` and `dishes.json` directly into `data/raw/` and `intents.json` into `evals/cases/`. From the repository root, validate the supplied IDs, restaurant links and sample case structure with

```powershell
backend/.venv/Scripts/python.exe backend/scripts/seed.py --check
```

Set `DATABASE_URL` in `backend/.env` to a PostgreSQL connection URI for the intended Twiggy database. Run the following to apply the catalogue schema and insert or update rows by their original IDs in one transaction.

```powershell
backend/.venv/Scripts/python.exe backend/scripts/seed.py
```

The import converts whole rupees to integer paise, preserves spice level zero found in v1 and stores descriptions as untrusted text. Rerunning refreshes matching rows and leaves unrelated records alone. Sample intents stay in the evaluation folder.

## Project structure

```text
Twiggy/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/          # Auth, profiles, eval token, commerce, chat and SSE routes
│   │   ├── core/               # Settings, authentication and shared error handling
│   │   ├── db/
│   │   │   └── migrations/     # Database session setup and schema migrations
│   │   ├── models/             # Persistent database models
│   │   ├── schemas/            # Typed request, response and shared domain schemas
│   │   ├── services/           # Commerce logic, guardrails, ETA and checkout transactions
│   │   ├── mcp/
│   │   │   └── tools/          # MCP server setup and typed tool handlers
│   │   ├── agent/
│   │   │   └── providers/      # Genie loop, MCP client, conversation state and model adapters
│   │   └── simulator/          # Order-status progression
│   ├── scripts/               # JSON import and database seed commands
│   └── tests/
│       ├── unit/              # Diet, allergens, budget, pricing and ETA checks
│       ├── integration/       # Auth, isolation, checkout transactions and lifecycle
│       └── mcp/               # Real MCP client, schemas and confirmation contract checks
├── frontend/
│   ├── public/                # Static assets
│   └── src/
│       ├── components/
│       │   ├── chat/          # Conversation, composer and streamed replies
│       │   ├── cart/          # Live cart and order preview
│       │   └── tool-trace/    # Visible tool calls and results
│       ├── features/
│       │   ├── auth/          # Sign-up and login
│       │   └── profile/       # Address, location, diet, allergens and budget
│       ├── hooks/             # Chat streaming, cart refresh and tracking hooks
│       ├── lib/               # API client and SSE handling
│       └── types/             # Frontend data contracts
├── data/
│   └── raw/                   # Organizer-supplied restaurant and dish JSON files
├── evals/
│   ├── cases/                 # Supplied intents and expected outcomes
│   └── results/               # Generated evaluation reports
└── README.md
```

`backend/app/main.py` composes the FastAPI service and MCP mount. `frontend/src/main.tsx` starts React. The `.gitkeep` files retain empty directories in Git.

## Backend responsibilities

The API routes and MCP handlers call shared commerce services. These services enforce user ownership, diet and allergen restrictions, spending rules, restaurant availability, cart updates and order confirmations.

Genie uses its MCP client to discover and invoke the same tools available to external assistants. It forwards the authenticated user's identity and streams replies and tool events to the browser. Model provider adapters live in `backend/app/agent/providers/`.

The required tools are `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`. Cart editing support will cover quantity changes, removals and replacements.

The evaluation-token route is `POST /api/eval/token`. Each request creates a fresh user with the supplied profile and returns a bearer token usable at `/mcp`.

## Planned data model

| Table | Main contents |
| --- | --- |
| `users` | Authentication identity, address, latitude, longitude, city, diet, allergens and budget |
| `restaurants` | Restaurant details, opening hours, latitude, longitude and city |
| `dishes` | Restaurant reference, vegetarian/Jain/egg flags, allergens, spice, price and preparation time |
| `carts` | User ownership and cart version |
| `cart_items` | Cart reference, dish reference and quantity |
| `orders` | User ownership, total, status, delivery details and timestamps |
| `order_items` | Purchased item and price snapshots |
| `order_confirmations` | Confirmation ID, user ID, cart hash, total, expiry and used state |

Money will be stored as integer paise. A changed cart needs a new preview. Confirmation consumption and order creation belong in one database transaction.

## Implementation sequence

1. Deploy a minimal backend and frontend on day 1.
2. Add database migrations, JSON seeding, authentication, profiles and the evaluation-token route.
3. Implement commerce services and MCP tools, then verify them through a real MCP client.
4. Connect Genie through MCP and build chat, tool traces and the live cart panel.
5. Run at least 25 supplied intents, record the required metrics, and complete deployment checks and submission documentation.

The live demo uses Railway, Neon, Vercel and Gemini. The project still needs its evaluation report and `ARCHITECTURE.md`.
