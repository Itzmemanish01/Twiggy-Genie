# Twiggy Genie

Folder scaffold for the AccioJob food-ordering assistant. The planned stack uses FastAPI, the official Python MCP SDK with Streamable HTTP at `/mcp`, PostgreSQL, and a React/Vite frontend. Genie runs inside the backend and connects to `/mcp` as an authenticated MCP client. Chat responses and tool activity stream to the frontend over SSE.

The baseline exposes a health check and an empty MCP server. The React page displays the API connection status. The catalogue migration and seed script are available. Ordering and authentication are planned.

## Local setup on Windows

From the project root, use Python 3.12 and Node.js with npm. In the first PowerShell terminal run

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload
```

In a second terminal from the same project root run

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

Open http://localhost:5173 and check for “API connected”. FastAPI serves http://127.0.0.1:8000/health and Streamable HTTP at http://127.0.0.1:8000/mcp. Use an MCP client for the latter. To check the frontend build run `npm.cmd --prefix frontend run build`.

For later integration copy `backend/.env.example` to `backend/.env` and configure PostgreSQL and Gemini there. Put restaurant and dish JSON in `data/raw/` and sample intents in `evals/cases/`. These local inputs are ignored by Git.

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

Files directly inside parent folders will be added with their implementation. For example, `backend/app/main.py` will compose the FastAPI service and MCP mount, while `frontend/src/main.tsx` will start React. The `.gitkeep` files retain empty directories in Git.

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

The hosting choices remain Render or Railway for the backend, Neon or Supabase for PostgreSQL, and Vercel for the frontend. The model provider remains Gemini or Groq. `ARCHITECTURE.md`, environment examples and dependency manifests will accompany the implementation once those choices and configuration are established.
