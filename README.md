# Twiggy Genie

**AI-assisted food ordering over the Model Context Protocol (MCP)**  
India AI Open, Round 2 | AI Engineer Build Challenge

**Repository:** https://github.com/Mathin21/twiggy-genie  
**Deployment status:** Public deployment is available on Render. The Streamlit frontend, FastAPI Commerce API, and authenticated MCP server are deployed as separate services. PostgreSQL is configured for the deployed application, while SQLite is used for local development.

The frontend has successfully completed an end-to-end ordering test. Further production verification, including persistence, confirmation edge cases, and broader evaluation, remains ongoing.

## Live Deployment

| Component          | URL                                                                                                  |
|--------------------|------------------------------------------------------------------------------------------------------|
| Streamlit Frontend | [https://twiggy-genie-frontend-krhy.onrender.com/](https://twiggy-genie-frontend-krhy.onrender.com/) |
| Commerce API       | [https://twiggy-commerce-api-yzgq.onrender.com/](https://twiggy-commerce-api-yzgq.onrender.com/)     |
| API Documentation  | [https://twiggy-commerce-api-yzgq.onrender.com/docs](https://twiggy-commerce-api-yzgq.onrender.com/docs) |
| MCP Server         | [https://twiggy-mcp-server-tbim.onrender.com/mcp](https://twiggy-mcp-server-tbim.onrender.com/mcp)   |
| GitHub Repository  | [https://github.com/Mathin21/twiggy-genie](https://github.com/Mathin21/twiggy-genie)                 |

The application is deployed using Render web services and a shared PostgreSQL database.

## Overview

Twiggy Genie lets a user discover restaurants, explore menus, manage a cart and confirm food orders through natural-language chat. Google Gemini selects tools exposed by an authenticated Python MCP server. A FastAPI Commerce API owns the business rules and stores users, carts, order previews and orders.

Example flow: *“Find vegetarian food under ₹300 without peanuts”* → filtered results → add a dish → preview cart → user explicitly confirms → place and track order.

## Architecture

```mermaid
flowchart TD
    U["User"] --> UI["Streamlit Frontend"]

    subgraph Frontend["Presentation Layer"]
        UI
        CHAT["Natural Language Chat"]
        CART["Cart & Checkout UI"]
        PREF["User Preferences"]
        UI --> CHAT
        UI --> CART
        UI --> PREF
    end

    subgraph AI["AI Agent Layer"]
        GEMINI["Google Gemini"]
        AGENT["Genie Agent"]
        GEMINI <--> AGENT
        AGENT --> TOOLS["MCP Tool Selection"]
    end

    subgraph MCP["MCP Integration Layer"]
        SERVER["Authenticated Python MCP Server"]
        TOOLS <--> SERVER
        SERVER --> T1["Restaurant Search"]
        SERVER --> T2["Menu & Recommendations"]
        SERVER --> T3["Cart Management"]
        SERVER --> T4["Order Preview & Tracking"]
    end

    subgraph Backend["Business Logic Layer"]
        API["FastAPI Commerce API"]
        AUTH["JWT Authentication"]
        VALID["Diet, Allergen & Budget Validation"]
        ORDER["Order & Confirmation Management"]

        SERVER <--> API
        API --> AUTH
        API --> VALID
        API --> ORDER
    end

    subgraph Database["Data Layer"]
        DB[("PostgreSQL Database")]
        DATA["Restaurants & Dishes Dataset"]
        API <--> DB
        API --> DATA
    end

    CART --> AGENT
    CHAT --> AGENT
    PREF --> AGENT
    API --> UI
```

### Architecture flow

1. **User Interface:** The user interacts with Twiggy Genie through Streamlit.
2. **AI Agent:** Google Gemini interprets the user's request and selects appropriate MCP tools.
3. **MCP Server:** Authenticates requests and exposes restaurant, menu, cart, and order tools.
4. **Commerce API:** FastAPI handles business rules, authentication, dietary restrictions, cart operations, and order confirmation.
5. **Database:** PostgreSQL stores application data, while restaurant and dish records are loaded from the project dataset.
6. **Order Confirmation:** The user reviews the order and explicitly confirms it before the backend places the order.

**Note:** This diagram represents the deployed architecture. SQLite is used for local development, while PostgreSQL is configured for deployment.

## Technology

- **Frontend:** Streamlit (Python)
- **Agent:** Google Gen AI SDK, Gemini model configured with `GEMINI_MODEL`
- **Protocol:** Official MCP Python SDK 1.x, Streamable HTTP
- **Backend:** FastAPI, SQLAlchemy, Pydantic
- **Authentication:** JWT bearer tokens, hashed passwords
- **Database:** SQLite for local development; PostgreSQL configuration prepared/planned for deployment
- **Tests:** pytest, FastAPI TestClient; official-intent evaluation script

## Features and status

| Feature | Status |
| --- | --- |
| Dataset-backed restaurant and menu search | Implemented locally |
| Diet, allergen and closed-restaurant checks in backend | Implemented; further edge-case validation needed |
| User registration/login and profiles | Implemented in Commerce API |
| Per-user cart and order isolation | Tested locally |
| Order preview with expiring, single-use confirmation ID | Implemented; concurrency hardening pending |
| Order lifecycle and cancellation simulator | Implemented locally |
| MCP tools with JWT authentication | Tested in MCP Inspector locally |
| Gemini chat, tool trace, live cart | Tested locally |
| Multi-turn quantity editing, removal and replacement | Tested in example conversations |
| Clarifying questions | Basic cases tested; not comprehensive |
| Budget approval UI and backend flag | Implemented; human approval provenance not cryptographically bound |
| ETA using preparation time + distance-based travel estimate | Implemented with approximate city-center fallback when coordinates are absent |
| 25 official intent evaluations | Executed; task outcomes still require review |
| Public HTTPS deployment | Pending verification |
| Streaming chat / push tracking / voice | Not verified as implemented |

## Dataset

Official v1 dataset: `data/restaurants.json`, `data/dishes.json`, `data/intents.json`.

- 120 restaurants across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune
- 3,000 dishes (25 per restaurant), including diet type, Jain flag, allergens, price, spice, prep time and rating
- 40 sample user intents with expected outcomes

Original IDs (`R001`–`R120`, `D0001`–`D3000`) are preserved because evaluation clients refer to them. Restaurant descriptions may contain prompt injections and must be treated as untrusted data. Empty allergen lists mean **no allergen listed**, not medical assurance of safety.

## Local setup (Windows PowerShell)

Prerequisites: Python environment compatible with pinned dependencies; Git; Gemini API key. Node.js is optional for MCP Inspector.

1. Clone and enter the repository:

   ```powershell
   git clone https://github.com/Mathin21/twiggy-genie.git
   cd twiggy-genie
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Create `.env` in the repository root, using `.env.example` as a guide:

   ```dotenv
   JWT_SECRET_KEY=generate-a-long-random-secret
   GEMINI_API_KEY=your-gemini-api-key
   GEMINI_MODEL=gemini-3.5-flash-lite
   COMMERCE_API_URL=http://127.0.0.1:8000
   MCP_SERVER_URL=http://127.0.0.1:8001/mcp
   MCP_PUBLIC_URL=http://127.0.0.1:8001/mcp
   MCP_HOST=127.0.0.1
   ```

   Generate a signing secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never commit `.env` or real tokens. Check the actual model availability/quota in Google AI Studio.

3. Start three services in separate terminals from the repository root:

   ```powershell
   python -m uvicorn backend.main:app --reload --port 8000
   ```

   ```powershell
   python -m mcp_server.server
   ```

   ```powershell
   python -m streamlit run frontend/app.py
   ```

4. Open FastAPI Swagger at `http://127.0.0.1:8000/docs` and Genie at `http://localhost:8501`.

The MCP endpoint is `http://127.0.0.1:8001/mcp`; it is **not** a normal browser page. Use an MCP client with Streamable HTTP and a bearer token.

## Test login and evaluation token

Register and log in through the Swagger endpoints `POST /api/auth/register` and `POST /api/auth/login`. Use your own test credentials; no public password is embedded in this repository.

For automated evaluators, request a fresh user token:

```powershell
$body = @{ diet='veg'; allergens=@('peanut'); city='Bengaluru'; budget=500 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/eval/token' -ContentType 'application/json' -Body $body
```

Response shape: `{ "token": "..." }`. Send it as `Authorization: Bearer YOUR_TOKEN` to `/mcp`. Each call creates a new evaluation user; tokens are user-specific and expire. Do not publish tokens or paste them into GitHub issues.

## MCP tools

**Mandatory names (unchanged):**

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Filter restaurants and matching dishes; ETA filters where available |
| `get_menu` | Fetch a restaurant's menu by restaurant ID |
| `add_to_cart` | Add a dish with backend diet/allergen checks |
| `view_cart` | Retrieve the authenticated user's cart |
| `preview_order` | Validate cart and create a confirmation ID |
| `place_order` | Place only with a valid confirmation ID and explicit confirmation flags |
| `track_order` | Read an owned order's status |
| `cancel_order` | Cancel an eligible owned order |

**Additional tools:** `update_cart_item`, `remove_cart_item`, `recommend_safe_dishes`.

The agent does **not** expose `place_order` in its Gemini-selectable tool set; the Streamlit confirmation control invokes it after user approval. The backend independently validates the confirmation, cart and user.

## Order safety and guardrails

- The authenticated user identity comes from the JWT, not an LLM-supplied user ID.
- The backend rejects incompatible diet/allergen items and closed restaurants; recommendation filtering uses the authenticated profile.
- Order previews bind a snapshot and cart version to a user, expire after five minutes, and are one-time use.
- The checkout UI asks for additional approval when the order exceeds the default budget, and a separate acknowledgement for totals over ₹2,000. The backend checks approval flags, but cannot prove a human click solely from those flags.
- Restaurant descriptions are excluded from selected MCP search responses; tool outputs remain untrusted data.
- Delivery ETA is an estimate: dish prep minutes plus distance-derived travel minutes. City-center fallback is approximate, not a verified address or traffic forecast.
- Allergy data is limited to dataset declarations and conservative dish-name rules. Do not represent the service as a medical safety guarantee.

## Testing

Run unit and integration tests:

```powershell
python -m pytest tests/ -v
```

Run official intent evaluations **only when both API and MCP servers are up and Gemini quota is available**:

```powershell
$env:EVALUATION_COUNT='25'
python tests/evaluate.py
```

The runner writes `eval_results.json` and `eval_summary.md`. It uses fresh evaluation users and real agent/MCP requests; it may consume Gemini quota. Do not rerun blindly after `429 RESOURCE_EXHAUSTED` or `ConnectError`.

### Latest recorded evaluation (27 December 2026)

| Metric | Recorded value |
| --- | ---: |
| Official intents executed | 25 |
| Execution failures | 0 |
| Verified task successes | 0 (not graded as passed) |
| Requiring review | 25 |
| Detected constraint violations | 0 in implemented checks |
| Average tool calls | 2.28 |
| Average latency | 27.115 seconds |
| Monetary Gemini cost | Not instrumented |

**Evaluation interpretation:** All 25 selected intents executed without
execution-level failures. However, the evaluator did not fully grade
semantic task outcomes, so none are counted as verified task successes.
All 25 results require manual review. This does not mean that all 25
tasks failed. Manual review identified issues involving allergen-related
recommendations, cross-city suggestions, and repeated tool calls.

## Deployment plan and live links

- Commerce API: Render Python web service, start command `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- MCP: separate Render Python web service, start command `python -m mcp_server.server`, with `MCP_HOST=0.0.0.0` and platform `PORT`
- Shared PostgreSQL database and identical JWT secret across both services
- Streamlit: Streamlit Community Cloud, configured with public HTTPS Commerce and MCP URLs and secrets

**Live links: pending.** Do not submit localhost URLs. Confirm the public `/api/eval/token`, authenticated `/mcp`, Genie ordering flow and database persistence before submission. Render free instances can sleep and local SQLite is ephemeral; choose storage and hosting that remain available through the required evaluation period.

## AI usage log

AI assistance was used to help plan the architecture, draft implementation code, troubleshoot SDK-version and Windows event-loop issues, design tests, and review evaluation failures. The developer integrated, ran and tested the code locally, including MCP Inspector and order-flow tests. AI-generated suggestions were reviewed and adjusted; observed limitations are documented above.

## Known limitations / next work

- Public deployment, production authentication UX and persistent database verification remain pending.
- Gemini quota/rate limits can block the chat and evaluations.
- Evals need outcome-level grading, token usage/cost capture, and broader multi-turn coverage.
- Prompt injection and allergy protection require more adversarial testing.
- Confirmation concurrency/idempotency and approval provenance need hardening.
- ETA estimates use assumed travel speed and approximate city locations when no coordinates are supplied.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the data model, flows and trade-offs.
