# Twiggy Genie architecture

Source baseline: Phase 3 (`e8bdb9b`), reviewed for Phase 4 on 24 December 2026. Twiggy is a food-ordering simulator: no restaurant integration, payment or physical delivery occurs.

## System overview

```mermaid
flowchart LR
    User[User] --> Web[React / Vite on Vercel]
    Web -->|Bearer HTTP and SSE| API[FastAPI on Railway]
    External[External MCP client] -->|Bearer Streamable HTTP /mcp| MCP[FastMCP]
    API --> Chat[Genie chat orchestration]
    Chat -->|Search and edit proposals| Gemini[Gemini]
    Chat -->|Authenticated loopback MCP| MCP
    API -->|Browse and explicit actions| Commerce[Shared commerce functions]
    MCP --> Commerce
    API --> Auth[Accounts and sessions]
    Auth --> DB[(Neon PostgreSQL)]
    Commerce --> DB
```

FastAPI and FastMCP run in one process. The same 13 typed commerce functions are exposed as MCP tools and HTTP POST routes. There is no separate MCP microservice, queue or delivery worker. Backend and database are deployed in Singapore; Vercel serves the frontend.

## Components

| Source | Responsibility |
| --- | --- |
| `backend/app/main.py` | App lifecycle, authentication middleware, CORS, host validation, HTTP/MCP registration |
| `backend/app/core/accounts.py` | Signup/login, session revocation, profile validation and updates |
| `backend/app/services/commerce.py` | Search, constraints, transactional carts, confirmation and simulated orders |
| `backend/app/agent/chat.py` | Conversation routing, Gemini requests, authenticated MCP client and SSE events |
| `backend/app/agent/actions.py`, `preferences.py`, `profile_edits.py` | Explicit action parsing, search preferences and profile-edit parsing |
| `backend/app/agent/telemetry.py` | Evaluation metrics and completed tool-call observations |
| `backend/app/api/routes/orders.py` | Order status SSE snapshots and updates |
| `frontend/src/lib/genie.ts` | HTTP client, shared frontend contracts and event parsing |
| `frontend/src/components/`, `features/`, `hooks/useOrders.ts` | Browse, chat, account/profile forms and tracking |
| `backend/scripts/` | SQL migrations, catalogue import and external MCP verification |

Empty scaffold directories are not additional implemented layers. Database access uses parameterized psycopg SQL; SQLAlchemy/Alembic packages are not the persistence implementation.

## Authentication and isolation

Signup stores an email, profile and scrypt password hash with a random salt. Login uses a constant-time comparison. Guest/evaluation token creation inserts a new isolated user. A session token is random; only its SHA-256 digest is stored, with a seven-day expiry. The browser keeps the bearer in tab `sessionStorage`. Closing the tab loses browser access but does not immediately revoke the database session; logout does.

Middleware authenticates each protected request and sets the user in a request context. Commerce queries derive ownership from that identity, never a client-supplied user ID. Cart changes also refresh the profile under the cart lock. External MCP clients must supply the same bearer header on every request. This custom bearer interface does not implement OAuth discovery.

Public routes are health, signup/login, evaluation-token creation and API documentation. CORS permits the configured frontend origin. FastMCP validates configured hosts/origins against DNS rebinding. TLS is terminated by the hosting providers. An authenticated database operation is needed to test database health; `/health` alone reports process availability.

## Agent and MCP decision flow

```mermaid
flowchart TD
    Message[Chat message and current session] --> Parse[Resolve explicit commands and pending choices]
    Parse -->|Explicit checkout approval| Confirm[Deterministic confirmation handler]
    Parse -->|Explicit edit or search| MCP[Authenticated MCP tool call]
    Parse -->|Ambiguous natural language| Model[Gemini with allowlisted context]
    Model -->|Clarification| Reply[Reply to user]
    Model -->|Search| MCP
    Model -->|Proposed edit| Choice[Show real candidates and request selection]
    Choice -->|User selects| MCP
    Confirm --> MCP
    MCP --> Validate[Server validation and database transaction]
    Validate --> Events[SSE reply / tool / cart / preview / order events]
```

The agent connects through the official Python MCP client to its own `/mcp`, forwarding the current bearer. The model can propose searches or cart edits; it cannot place an order. Explicit actions and checkout approvals follow deterministic handlers. Session `last_search` JSON preserves displayed options, serving count, focus and pending clarification. It is not a complete transcript or long-term preference-learning system.

Restaurant descriptions are untrusted and excluded from model inputs. Catalogue/session fields sent to Gemini are allowlisted. The server resolves dish IDs against actual catalogue rows and rechecks constraints. These controls reduce injection exposure; they do not prove universal prompt-injection resistance. Client software still controls whether a confirmation call represents a real human approval.

## Search, constraints and pricing

Search combines city, open status, keyword/cuisine, price, spice, diet and allergen constraints. Requested serving count reduces the affordable per-item ceiling. Dish IDs distinguish repeated names. Follow-up recommendations use displayed options or the same restaurant/cuisine rather than a vector database.

Vegetarian, Jain and eggetarian compatibility uses catalogue flags; `nonveg` deliberately selects non-vegetarian dishes. Allergen aliases are normalized (for example, peanuts to peanut and milk to dairy). Enforcement depends on supplied catalogue accuracy and is not a real-world allergen guarantee. `is_open` is the availability source; opening-hours text is not evaluated against the current clock.

Dish prices are stored as integer paise and returned in rupees. A cart has a hard profile budget and one restaurant. ETA is preparation time plus approximately three minutes per kilometre using coordinates; missing user coordinates use the city's mean restaurant location. This menu ETA is separate from the four-minute order simulation.

## Database relationships

```mermaid
erDiagram
    RESTAURANTS ||--o{ DISHES : offers
    USERS ||--o{ SESSIONS : authenticates
    USERS ||--o| CARTS : owns
    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : references
    USERS ||--o{ ORDER_CONFIRMATIONS : previews
    USERS ||--o{ ORDERS : places
    ORDER_CONFIRMATIONS ||--o| ORDERS : consumed_by
```

Six idempotent SQL files define catalogue, users/sessions, commerce, session context, display names and high-value approval state. `carts.user_id` is its primary key; cart items reference it directly. `order_confirmations` stores UUID, user, cart version, JSON snapshot, expiry, used flag and first-approval flag. `orders` stores user, unique confirmation reference, purchase snapshot, placement timestamp and cancellation flag. There is no `order_items` table or persisted progressive order-status field.

## Checkout and concurrency

```mermaid
sequenceDiagram
    participant U as User / client
    participant S as Commerce service
    participant D as PostgreSQL
    U->>S: preview_order
    S->>D: Lock cart, validate and save snapshot/version
    D-->>U: Confirmation ID, five-minute expiry, total
    U->>S: place_order after first approval
    S->>D: Lock cart and validate preview
    alt Total above INR 2000, first approval pending
        S->>D: Persist first_approval_received
        S-->>U: Additional approval required
        U->>S: Same ID, confirm_high_value=true after second approval
        S->>D: Revalidate and atomically consume preview
    else Ordinary valid order
        S->>D: Atomically consume preview
    end
    S->>D: Create order, clear cart, increment version
    S-->>U: Order receipt
```

Cart mutations serialize with `SELECT ... FOR UPDATE`; invalid changes roll back. Any cart/profile change invalidates the preview version. Checkout checks user, version, full snapshot, expiry and unused state, and revalidates current commerce constraints. Preview consumption, order insertion and clearing the cart share a transaction. The unique confirmation reference prevents duplicate orders.

For totals strictly above INR 2,000, even a first call with `confirm_high_value=true` cannot skip the first stage. The first valid call records approval and returns a tool error/additional-confirmation response (HTTP 422 on the HTTP route). The second call needs the same still-valid preview and the boolean flag. Two API calls alone do not prove two human responses; clients must collect both.

## Orders and streaming

Statuses derive from database placement time: PLACED at 0 seconds, ACCEPTED at 5, PREPARING at 10, OUT_FOR_DELIVERY at 130, DELIVERED at 240. Cancellation locks the order, checks ownership and rejects attempts from dispatch onward. A cancelled order stays CANCELLED.

Chat SSE emits complete reply/tool/cart/profile/preview/order events; it does not stream individual model tokens. Order SSE sends an initial snapshot, polls at most five seconds apart or at the next status boundary, and closes when no active deliveries remain. The frontend reconnects after checkout or reopening My Orders. The two streams serve different purposes.

## Evaluation and operational trade-offs

The [evaluation runner](evals/README.md) uses fresh profiles, all 40 supplied cases, a bounded follow-up policy, constraint checks and a heuristic semantic judge. It records completed MCP calls, latency, provider token counts and estimated cost, not private reasoning. [Phase 3 results](evals/results/phase3.md): 37 passed, one safe no-match failure, two inconclusive. Zero observed violations is not proof of arbitrary-request safety. The no-match case has no compatible catalogue item under its budget; the inconclusive cases have a contradictory high-value budget and unverified injection exposure.

Shared HTTP/MCP functions avoid divergent business rules. PostgreSQL locks/snapshots favor consistency over throughput. Stateless HTTP MCP keeps service deployment simple; per-request database connections and polling SSE are suitable for the demonstration but would need capacity testing at scale. The simulator omits payments, real inventory, routing, email verification/password reset, durable conversation history and personalized learning.

See [external clients](docs/MCP_CLIENTS.md), [deployment and continuity](docs/DEPLOYMENT.md) and [Phase 4 evidence](docs/PHASE4_VERIFICATION.md). Future uptime depends on hosting accounts, quotas and billing; the current Railway trial does not cover the complete required period.
