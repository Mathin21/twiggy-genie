# Twiggy Genie Architecture

## System overview

Twiggy Genie is a Python-based food-ordering prototype with three components:

1. **Streamlit Genie:** collects user preferences, displays chat, MCP tool activity, cart and checkout approval controls.
2. **Gemini agent + MCP server:** the agent chooses read/cart-edit tools; authenticated Streamable HTTP MCP forwards operations to Commerce API.
3. **FastAPI Commerce API:** owns JWT auth, profiles, restaurant/menu filtering, guardrails, carts, previews, orders and status simulation.

### Request flow

```text
Browser / Streamlit UI
  |  (user request, session JWT)
  v
Gemini agent (agent/genie.py)
  |  MCP client: Streamable HTTP, Authorization: Bearer JWT
  v
MCP server (/mcp, mcp_server/server.py)
  |  validates JWT; calls Commerce API with same user's token
  v
FastAPI Commerce API (backend/main.py + routers)
  |  guardrails + order confirmation validation
  v
SQLAlchemy database (SQLite local / PostgreSQL on Render)

Gemini tool result -> agent response -> Streamlit chat + tool trace
Final checkout: Streamlit Confirm button -> MCP place_order -> API
```

**Trust boundaries:** Gemini and restaurant/menu content are untrusted. The Commerce API enforces user ownership and business rules. The model is not given direct permission to call `place_order` through the agent's permitted-tool list.

## Main modules

| Module | Responsibility |
| --- | --- |
| `backend/main.py` | FastAPI entry point, restaurant/menu/auth routes, router registration |
| `backend/database.py` | SQLAlchemy engine, session dependency |
| `backend/models.py` | Users, carts, cart items, orders, order items, confirmations |
| `backend/auth.py` | Password hashing, JWT issuance and current-user resolution |
| `backend/cart.py` | Cart mutations, quantities, ownership and diet/allergen validation |
| `backend/orders.py` | Preview, confirmation, placement, tracking and cancellation |
| `backend/guardrails.py` | Diet/allergen/restaurant and budget checks |
| `backend/recommendations.py` | Filtered safe-dish candidates |
| `backend/delivery.py` | Haversine distance and estimated delivery time |
| `backend/data_safety.py` | Allowlist-based removal of unneeded untrusted text |
| `mcp_server/auth.py` | JWT verifier for MCP requests |
| `mcp_server/tools.py` | MCP-to-Commerce API tool adapters |
| `mcp_server/server.py` | Streamable HTTP MCP server and tool registration |
| `agent/genie.py` | Gemini function declarations, MCP tool loop and response generation |
| `agent/clarification.py` | Basic deterministic ambiguity checks |
| `frontend/app.py` | Streamlit UI, live cart, trace and confirmation controls |
| `tests/evaluate.py` | Official-intent runner and partial outcome audit |

## Data model

```text
User (id, email, password_hash, address, city, diet, allergens, budget)
  1 --- 1 Cart (id, user_id, version)
             1 --- * CartItem (dish_id, restaurant_id, quantity, unit_price)
  1 --- * Order (id, user_id, restaurant_id, status, total_amount, confirmation_id)
             1 --- * OrderItem (dish_id, dish_name, quantity, unit_price)
  1 --- * OrderConfirmation (confirmation_id, cart_snapshot,
                             cart_version, total_amount, expires_at, used,
                             requires_extra_confirmation, extra_confirmed)
```

Restaurant and dish catalogue entries are loaded from versioned JSON files; their original IDs remain stable for hidden tests. Cart and order ownership is keyed by authenticated user ID. A single active cart holds dishes from one restaurant.

## Authentication and isolation

1. Normal users register and log in through FastAPI; passwords are hashed.
2. `POST /api/eval/token` creates a fresh user from a diet/allergens/city/budget profile and returns `{ "token": "..." }`.
3. MCP clients send `Authorization: Bearer <JWT>` to `/mcp`.
4. MCP token verifier checks JWT signature/expiry and user existence.
5. Tool adapters forward the bearer token to FastAPI, which independently resolves the user and checks ownership.

Do not put JWTs in tool arguments or URLs. The JWT signing key must match across API and MCP services. Current JWT resource-audience handling is a documented compatibility limitation and needs hardening for production.

## Order preview and confirmation

1. `add_to_cart` validates dish, diet, allergens, city, open restaurant and quantity.
2. `preview_order` revalidates cart items and prices; creates a random confirmation ID with a snapshot, cart version and five-minute expiry.
3. Streamlit displays items, total, budget warning and explicit approval controls.
4. Only the user-controlled confirmation action invokes `place_order`.
5. Backend checks user ownership, unused/unexpired confirmation, matching cart version/snapshot, current guardrails and required budget flags.
6. Confirmation is consumed, order and order items are persisted, and cart is cleared.

**Trade-off:** The code contains a conditional confirmation claim, but simultaneous cart changes and concurrent checkout require stronger transaction/idempotency tests. A boolean approval field does not independently attest to a human click.

## Order lifecycle

`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`

`CANCELLED` is terminal. The local simulator advances statuses based on elapsed time when orders are read. Cancellation is allowed only in early stages. This is demonstration behavior, not a real delivery dispatch system.

## Guardrails

- Diet: veg, Jain-friendly vegetarian, eggetarian, nonveg rules.
- Allergens: normalized dataset lists plus conservative name-based checks for obvious ingredients.
- Closed restaurants cannot accept cart additions/orders.
- Budget: explicit over-budget approval; separate approval over ₹2,000.
- Prompt injection: restaurant descriptions treated as untrusted; selected MCP responses omit them using field allowlists.
- Clarification: deterministic checks for ambiguous cart references plus Gemini instructions.

The dataset does not provide medically certified ingredient information; the system cannot guarantee allergy safety. Some evaluation answers still contained unsafe or cross-city recommendations even when cart mutations were protected.

## Search and delivery ETA

Restaurant filtering supports city, cuisine, rating, availability and optional dish-level veg/price/ETA filters. ETA is calculated per dish:

`estimated ETA (minutes) = prep_minutes + estimated travel_minutes`

Distance uses Haversine coordinates; travel time assumes 20 km/h and a five-minute minimum. If customer coordinates are absent, a city-center fallback is used and the result must be labeled approximate. The implementation does not use traffic, courier availability or verified address geocoding.

## MCP contract

Mandatory tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

Additional tools: `update_cart_item`, `remove_cart_item`, `recommend_safe_dishes`.

Transport: Streamable HTTP at `/mcp`; authenticated per user. MCP Inspector was used for local verification. The agent's permitted tool set excludes `place_order`; the frontend invokes it only after a user action.

## Evaluation and observability

- Unit/integration tests via pytest and FastAPI TestClient.
- Official runner executes 25 of 40 sample intents using fresh evaluation users and actual Gemini/MCP calls.
- Last recorded run: 25 executed, 0 execution failures, 25 needs-review, 2.28 average tool calls, 27.115-second average latency; monetary cost not instrumented.
- The runner does **not** yet verify every semantic expectation. Review found allergy-conflicting suggestions, cross-city results and repeated tool calls.
- Gemini API quotas can return 429; MCP downtime can return ConnectError. Log sensitive data sparingly and redact credentials.

## Deployment topology

```text
                 Internet
                    |
                    v
          Streamlit Frontend (Render)
                    |
                    v
             Gemini AI Agent
                    |
                    v
          MCP Server (Render)
          HTTPS /mcp endpoint
                    |
                    v
          FastAPI Commerce API
              (Render Service)
                    |
              +-----+-----+
              |           |
              v           v
         PostgreSQL   JSON Datasets
          Database   Restaurants & Dishes
```

Both Render services must use the same `JWT_SECRET_KEY`. Configure `COMMERCE_API_URL`, `MCP_PUBLIC_URL`, `MCP_SERVER_URL`, `DATABASE_URL`, `GEMINI_API_KEY` and `GEMINI_MODEL` as environment variables, not committed secrets. The API and MCP can be consolidated under one domain later if necessary.

**Deployment status:** Pending. Public URLs must be added only after verification. Render free web services spin down; ephemeral SQLite is unsuitable for persistent orders. The application must remain accessible through the evaluation period.

## Engineering trade-offs and next work

1. SQLite simplifies local development; PostgreSQL is configured for the deployed multi-service application.
2. Python/Streamlit accelerated delivery; richer streaming UI is not fully verified.
3. Tool results are sanitized to reduce injection surface; semantic output validation remains important.
4. Gemini can loop across many tools; tighter retrieval limits and deterministic candidate selection should reduce latency and TPM usage.
5. Approval UX and single-use confirmation checks exist; transactional idempotency and stronger approval provenance remain to be tested.
6. End-to-end evaluation is reproducible but not yet a full task-success grader or cost report.
