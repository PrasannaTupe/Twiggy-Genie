# Twiggy Genie — Project Structure

**Stack:** Next.js + FastAPI + Supabase + Clerk + OpenRouter + MCP

## 1. Structure principles

The project uses a modular monolithic backend rather than multiple microservices.

- One FastAPI application owns backend business logic.
- One Next.js application owns the user interface.
- Supabase PostgreSQL stores application data.
- The AI Gateway is the only module that calls OpenRouter.
- The MCP server exposes shared Python commerce tools.
- Dataset import and evaluation scripts are separate from runtime application code.
- No admin dashboard is required for the initial version.

## 2. Repository layout

```text
twiggy-genie/
│
├── docs/
│   ├── SRS.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── DATASET_IMPORT_AND_EVALUATION.md
│   ├── API_CONTRACT.md
│   ├── MCP_CONTRACT.md
│   ├── PROJECT_STRUCTURE.md
│   └── GUARDRAILS.md
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   │
│   │   ├── api/
│   │   │   ├── router.py
│   │   │   └── routes/
│   │   │       ├── health.py
│   │   │       ├── auth.py
│   │   │       ├── profile.py
│   │   │       ├── restaurants.py
│   │   │       ├── dishes.py
│   │   │       ├── cart.py
│   │   │       ├── orders.py
│   │   │       └── chat.py
│   │   │
│   │   ├── auth/
│   │   │   ├── clerk.py
│   │   │   ├── evaluation.py
│   │   │   ├── mcp_auth.py
│   │   │   └── dependencies.py
│   │   │
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── profile.py
│   │   │   ├── restaurant.py
│   │   │   ├── dish.py
│   │   │   ├── cart.py
│   │   │   ├── order.py
│   │   │   ├── conversation.py
│   │   │   └── prompt.py
│   │   │
│   │   ├── schemas/
│   │   │   ├── common.py
│   │   │   ├── auth.py
│   │   │   ├── profile.py
│   │   │   ├── restaurant.py
│   │   │   ├── dish.py
│   │   │   ├── cart.py
│   │   │   ├── order.py
│   │   │   ├── chat.py
│   │   │   └── tools.py
│   │   │
│   │   ├── services/
│   │   │   ├── restaurant_service.py
│   │   │   ├── dish_service.py
│   │   │   ├── cart_service.py
│   │   │   ├── order_service.py
│   │   │   ├── eta_service.py
│   │   │   ├── profile_service.py
│   │   │   └── order_simulator.py
│   │   │
│   │   ├── tools/
│   │   │   ├── registry.py
│   │   │   ├── restaurant_tools.py
│   │   │   ├── dish_tools.py
│   │   │   ├── cart_tools.py
│   │   │   └── order_tools.py
│   │   │
│   │   ├── ai/
│   │   │   ├── gateway.py
│   │   │   ├── openrouter_client.py
│   │   │   ├── prompt_service.py
│   │   │   ├── orchestrator.py
│   │   │   └── conversation_service.py
│   │   │
│   │   ├── mcp/
│   │   │   ├── server.py
│   │   │   ├── transport.py
│   │   │   └── tool_adapter.py
│   │   │
│   │   ├── guardrails/
│   │   │   ├── dietary.py
│   │   │   ├── allergens.py
│   │   │   ├── ordering.py
│   │   │   ├── confirmations.py
│   │   │   └── prompt_injection.py
│   │   │
│   │   ├── db/
│   │   │   ├── supabase.py
│   │   │   ├── repositories/
│   │   │   │   ├── user_repository.py
│   │   │   │   ├── restaurant_repository.py
│   │   │   │   ├── dish_repository.py
│   │   │   │   ├── cart_repository.py
│   │   │   │   ├── order_repository.py
│   │   │   │   ├── prompt_repository.py
│   │   │   │   └── conversation_repository.py
│   │   │   └── migrations/
│   │   │
│   │   └── utils/
│   │       ├── ids.py
│   │       ├── time.py
│   │       ├── hashing.py
│   │       └── logging.py
│   │
│   ├── scripts/
│   │   ├── import_restaurants.py
│   │   ├── import_dishes.py
│   │   └── verify_dataset.py
│   │
│   ├── tests/
│   │   ├── test_auth.py
│   │   ├── test_restaurants.py
│   │   ├── test_dishes.py
│   │   ├── test_cart.py
│   │   ├── test_orders.py
│   │   ├── test_guardrails.py
│   │   └── test_mcp.py
│   │
│   ├── requirements.txt
│   ├── pyproject.toml
│   └── .env.example
│
├── frontend/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx
│   │   ├── restaurants/
│   │   │   └── page.tsx
│   │   ├── menu/
│   │   │   └── [restaurantId]/
│   │   │       └── page.tsx
│   │   ├── cart/
│   │   │   └── page.tsx
│   │   ├── orders/
│   │   │   ├── page.tsx
│   │   │   └── [orderId]/
│   │   │       └── page.tsx
│   │   └── profile/
│   │       └── page.tsx
│   │
│   ├── components/
│   │   ├── chat/
│   │   │   ├── ChatWindow.tsx
│   │   │   ├── ChatMessage.tsx
│   │   │   ├── ChatInput.tsx
│   │   │   └── ToolActivity.tsx
│   │   ├── cart/
│   │   │   ├── CartPanel.tsx
│   │   │   └── CartItem.tsx
│   │   ├── restaurants/
│   │   │   ├── RestaurantCard.tsx
│   │   │   └── RestaurantList.tsx
│   │   ├── menu/
│   │   │   └── DishCard.tsx
│   │   ├── orders/
│   │   │   ├── OrderSummary.tsx
│   │   │   └── OrderStatus.tsx
│   │   └── ui/
│   │
│   ├── hooks/
│   │   ├── useChat.ts
│   │   ├── useCart.ts
│   │   └── useOrders.ts
│   │
│   ├── lib/
│   │   ├── api.ts
│   │   ├── auth.ts
│   │   ├── types.ts
│   │   └── utils.ts
│   │
│   ├── package.json
│   └── .env.example
│
├── dataset/
│   ├── restaurants.csv
│   ├── restaurants.json
│   ├── dishes.csv
│   ├── dishes.json
│   ├── intents.json
│   └── readme.md
│
├── evaluation/
│   ├── run_eval.py
│   ├── evaluators/
│   │   ├── dietary.py
│   │   ├── allergens.py
│   │   ├── budget.py
│   │   ├── eta.py
│   │   └── confirmation.py
│   └── reports/
│
├── .gitignore
├── README.md
└── LICENSE
```

## 3. Backend module responsibilities

### API

Contains FastAPI route definitions, request parsing, response formatting and dependency injection.

Route handlers should call services or the shared tool layer instead of implementing business logic themselves.

### Auth

Handles Clerk authentication, evaluation tokens, MCP tokens and authenticated user resolution.

### Models and schemas

- `models/`: database-facing models and internal data structures.
- `schemas/`: Pydantic input and output contracts.

Keep API and MCP schemas aligned with their respective contract documents.

### Services

Own the commerce business logic:

- Restaurant discovery.
- Menu and dish discovery.
- Cart operations.
- Order previews and placements.
- Order status simulation.
- ETA calculation.
- Profile handling.

### Tools

Contains the canonical callable functions used by both the Genie orchestrator and MCP adapter.

### AI

Contains:

- Central AI Gateway.
- OpenRouter client.
- Prompt retrieval and caching.
- Genie orchestration.
- Conversation context management.

Only this layer should call OpenRouter.

### MCP

Implements the MCP protocol and maps MCP tool calls to the shared Python tool registry.

It must not duplicate business logic or call OpenRouter.

### Guardrails

Contains deterministic validation for diet, allergens, order confirmation, price constraints and prompt-injection handling.

### Database

Contains Supabase connection handling, repositories and schema migrations.

Repositories own database queries; services own business rules.

## 4. Frontend responsibilities

The Next.js frontend owns:

- Clerk sign-in and user session handling.
- Genie chat interface.
- Streaming response rendering.
- Visible tool-call activity.
- Live cart panel.
- Restaurant and menu browsing.
- Order preview and explicit confirmation UI.
- Order tracking.
- User profile and delivery details.

The frontend must not contain OpenRouter secrets or Supabase service-role credentials.

## 5. Dataset and evaluation responsibilities

### Dataset

Contains the original supplied dataset files. Preserve source IDs and keep the original files unchanged.

### Evaluation

Contains scripts that execute the sample intents and verify actual backend behavior.

At least 25 supplied intents must be run end to end.

Evaluation reports should be generated as files rather than manually written into the application database.

## 6. Configuration

Backend `.env.example`:

```env
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000

SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=

CLERK_SECRET_KEY=
CLERK_JWKS_URL=

OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openrouter/free

AI_REQUEST_TIMEOUT=30
AI_MAX_TOOL_ROUNDS=5

MCP_TOKEN_SECRET=
EVALUATION_TOKEN_SECRET=

DEFAULT_TIMEZONE=Asia/Kolkata
```

Frontend `.env.example`:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api

NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
CLERK_SECRET_KEY=
```

Never commit real `.env` files.

Use separate secrets for token generation and signing where applicable. If the implementation uses a different token-generation design, document the exact configuration and remove unused variables.

## 7. Implementation boundaries

- Keep the backend as one FastAPI application initially.
- Do not introduce microservices for the initial version.
- Do not create separate commerce logic for MCP and Genie.
- Do not allow the LLM to access repositories or Supabase directly.
- Keep the AI Gateway independent from the commerce services.
- Keep the dataset importer independent from request-time API handlers.
- Use shared Pydantic schemas where appropriate.
- Add tests around business-critical operations.

This structure is the initial implementation target, not a requirement to create every empty file before development. Add modules when their functionality is implemented.