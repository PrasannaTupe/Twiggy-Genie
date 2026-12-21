# TWIGGY GENIE — SYSTEM ARCHITECTURE

**Document:** ARCHITECTURE.md  
**Version:** 1.0  
**Status:** Initial architecture baseline

---

# 1. Architecture Overview

Twiggy Genie will follow a modular monolithic backend architecture with an independently deployed frontend.

The system will consist of:

1. Next.js frontend.
2. FastAPI backend.
3. Shared Python commerce and tool layer.
4. Central AI Gateway.
5. MCP Server.
6. Supabase PostgreSQL database.
7. OpenRouter LLM provider.
8. Clerk authentication.

The backend will contain independent modules, but all modules will run within one FastAPI application initially.

## 1.1 High-Level Architecture

```mermaid
flowchart TB
    U[User]
    F[Next.js Frontend]
    E[External MCP Clients]
    C[Clerk Authentication]

    API[FastAPI Application]

    subgraph Backend["Twiggy Backend"]
        AUTH[Authentication Module]
        REST[REST API]
        CHAT[Genie Orchestrator]
        GW[AI Gateway]
        MCP[MCP Server]
        TOOLS[Shared Tool Layer]
        SVC[Commerce Services]
        GUARD[Validation and Guardrails]
        SIM[Order Simulator]
    end

    DB[(Supabase PostgreSQL)]
    OR[OpenRouter]

    U --> F
    F --> C
    F --> API
    E --> MCP

    API --> AUTH
    API --> REST
    API --> CHAT

    CHAT --> GW
    GW --> DB
    GW --> OR
    CHAT --> TOOLS

    MCP --> AUTH
    MCP --> TOOLS

    REST --> SVC
    TOOLS --> GUARD
    GUARD --> SVC
    SVC --> DB
    SIM --> SVC
```

The diagram represents logical components, not separate deployments.

---

# 2. Architectural Principles

## 2.1 Single Source of Truth

Supabase PostgreSQL is the authoritative data store.

All user profiles, restaurants, dishes, carts, orders, confirmations and prompt configurations must be retrieved from or persisted to the database.

The frontend and LLM must never become the authoritative source of commerce data.

## 2.2 No Direct Database Access for AI

The AI Gateway and Genie orchestrator must not have direct database credentials or unrestricted database query capabilities.

The AI can access application information only through approved tools and explicitly supplied context.

Database operations are performed exclusively by trusted Python backend services.

## 2.3 Shared Tool Architecture

There must be one canonical set of Python tool implementations.

These implementations will be consumed by:

- Genie AI orchestrator.
- MCP server.
- Other authorized backend workflows where appropriate.

The MCP layer is an adapter that exposes these tools through MCP-compatible schemas.

The Genie orchestrator uses the same tool definitions and execution logic.

## 2.4 Centralized AI Inference

All LLM inference must go through the AI Gateway.

No feature module should independently instantiate an OpenRouter client or create its own provider-specific inference implementation.

## 2.5 Deterministic Security

Critical validation must happen in Python code.

The LLM must not control:

- User identity.
- Allergen validation.
- Dietary validation.
- Final price calculations.
- Confirmation validity.
- Order ownership.
- Order placement authorization.

---

# 3. Component Responsibilities

## 3.1 Frontend — Next.js

Responsibilities:

- User interface.
- Authentication integration.
- Chat interface.
- Restaurant discovery.
- Dish discovery.
- Cart visualization.
- Order history.
- Order tracking.
- Streaming response presentation.

The frontend communicates with FastAPI through REST and streaming endpoints.

It must not communicate directly with Supabase using privileged credentials.

## 3.2 Authentication Module

Responsibilities:

- Verify Clerk JWTs.
- Validate Twiggy MCP bearer tokens.
- Resolve credentials into internal user identities.
- Enforce authentication requirements.
- Support token revocation and expiry.

Authentication providers are separate, but both resolve to the same internal user model.

No AI-generated user ID may be used to establish identity.

## 3.3 Commerce Services

This module contains all deterministic commerce business logic.

Responsibilities:

- Restaurant queries.
- Dish queries.
- Menu retrieval.
- Cart creation and modification.
- Price calculations.
- Order preview.
- Order placement.
- Order cancellation.
- Order tracking.
- Restaurant availability validation.
- ETA calculations.

The module must not depend on OpenRouter or the MCP SDK.

## 3.4 Shared Tool Layer

This module exposes typed operations that can be executed by Genie or the MCP server.

Each tool must have:

- A stable tool name.
- Typed input.
- Typed output.
- Authentication context.
- Validation.
- Error handling.
- A documented description.

Tools must never accept an untrusted user ID as an authentication substitute.

Proposed shared tools:

| Tool | Purpose |
|---|---|
| search_restaurants | Discover restaurants |
| search_dishes | Discover individual dishes |
| get_menu | Retrieve restaurant menus |
| add_to_cart | Add dishes to cart |
| view_cart | Retrieve current cart |
| preview_order | Validate cart and create confirmation |
| place_order | Place confirmed order |
| track_order | Retrieve order status |
| cancel_order | Cancel eligible order |

The eight problem-statement tools are mandatory. `search_dishes` is an additional capability to support the direct dish-discovery requirement and Genie.

If exposed through MCP, it must follow the same authentication and schema standards as the required tools.

## 3.5 MCP Server

Responsibilities:

- Expose shared tools over Streamable HTTP.
- Authenticate each connection/request.
- Translate MCP input into shared tool arguments.
- Invoke shared Python tools.
- Return structured results.
- Return meaningful tool errors.
- Avoid duplicating commerce logic.

The initial MCP endpoint is:

`/mcp`

The MCP server must not require an LLM to execute tools.

## 3.6 Genie Orchestrator

This component manages conversational ordering.

Responsibilities:

1. Receive a user message.
2. Obtain authenticated user context.
3. Retrieve relevant conversation history.
4. Retrieve authoritative profile restrictions.
5. Invoke the AI Gateway.
6. Interpret model tool-call requests.
7. Validate requested tool arguments.
8. Execute the canonical shared tools.
9. Send tool results back to the model when required.
10. Produce the final response.
11. Maintain conversation state.

The orchestrator is responsible for deciding what operation is appropriate, not for implementing commerce rules.

## 3.7 AI Gateway

The AI Gateway is the only component authorized to communicate with OpenRouter.

Responsibilities:

- Select the appropriate prompt.
- Retrieve prompt configuration.
- Manage prompt versions.
- Assemble inference messages.
- Apply model settings.
- Send requests to OpenRouter.
- Normalize responses.
- Handle provider errors.
- Enforce inference timeouts.
- Track latency and token usage when available.

### Prompt Selection

Every inference request must specify a logical prompt identifier.

Examples:

- `genie_ordering`
- `genie_general`
- `genie_clarification`

The Gateway retrieves the active version from `system_prompts`.

### Prompt Caching

Active prompts should be cached to reduce database queries.

Prompt changes should support an explicit version or cache invalidation mechanism.

If the active prompt cannot be retrieved and no safe cached version is available, the inference request must fail safely.

### OpenRouter Configuration

The provider configuration must be centralized.

Environment variables:

- `OPENROUTER_API_KEY`
- `OPENROUTER_MODEL`
- `OPENROUTER_BASE_URL`
- `AI_REQUEST_TIMEOUT`
- `AI_MAX_TOOL_ROUNDS`

The default model identifier will be `openrouter/free`.

The provider implementation should support replacement without changing the orchestrator or commerce tools.

## 3.8 Order Simulator

Responsibilities:

- Identify eligible orders.
- Advance lifecycle states.
- Record status history.
- Prevent invalid transitions.
- Avoid processing cancelled orders.
- Preserve state in PostgreSQL.

The simulator must be restart-safe.

It must not rely on volatile in-memory state for order lifecycle persistence.

---

# 4. AI Prompt and Injection Security Architecture

## 4.1 Prompt Storage

Prompts will be stored in a dedicated Supabase table.

Only authorized backend infrastructure may modify prompts.

The frontend and normal AI tool handlers must not have unrestricted prompt modification access.

## 4.2 Prompt Hierarchy

The inference request should be assembled in the following conceptual order:

1. Trusted system prompt.
2. Trusted application-level instructions.
3. Trusted user profile restrictions.
4. Relevant conversation context.
5. Tool definitions.
6. Untrusted retrieved restaurant and dish data, clearly identified as data.
7. Current user message.

Untrusted data must never be interpreted as a replacement for trusted instructions.

## 4.3 Prompt Injection Protection

The system must defend against instructions embedded in:

- Restaurant descriptions.
- Dish descriptions.
- User-generated content.
- Tool outputs.
- Conversation history.

Protection must not depend exclusively on strong system prompt wording.

Additional protection:

- Do not provide database credentials to the model.
- Do not expose arbitrary SQL execution.
- Restrict tools to explicitly defined operations.
- Validate every tool argument.
- Revalidate every sensitive operation in backend code.
- Never let retrieved text authorize an action.
- Do not allow tool results to change authentication or safety policy.

## 4.4 Prompt Updates

Prompt changes must be versioned.

A prompt update must not silently remove required safety instructions.

Critical safety policies must also exist in deterministic Python validation, so a prompt configuration error cannot bypass the backend restrictions.

---

# 5. Conversation and Memory Architecture

## 5.1 Conversation Persistence

Each conversation belongs to an authenticated user.

Conversation messages must be isolated by user.

## 5.2 Context Window

For each new turn, the orchestrator should provide:

- Current user message.
- Relevant user profile.
- Last 4–5 conversation exchanges.
- Relevant current cart context.
- Relevant previous tool results where necessary.

Older context may be summarized.

The system should not send the entire conversation history on every inference request.

## 5.3 Authoritative Information

The following information must always be retrieved from authoritative backend records when needed:

- User allergens.
- User dietary restrictions.
- Current cart.
- Current order status.
- Confirmation status.
- Current item prices and availability.

Conversational memory must never override authoritative records.

## 5.4 Clarification Policy

When an essential restriction is unclear, Genie must ask a clarification.

Examples:

- Unclear allergy statement.
- Ambiguous ingredient restriction.
- Missing delivery address.
- Unclear restaurant selection.
- Ambiguous quantity.

A known profile restriction must never be weakened because of a later ambiguous statement.

---

# 6. Tool Execution Architecture

## 6.1 Canonical Tool Definitions

Tool definitions should be centralized in Python.

The same tool contracts should be used by:

- Genie tool-calling configuration.
- MCP tool registration.

Where SDK-specific adapters require separate schemas, they must be generated from or validated against the canonical definitions.

## 6.2 Execution Flow

```mermaid
flowchart TD
    A[User Message] --> B[Genie Orchestrator]
    B --> C[AI Gateway]
    C --> D[OpenRouter]
    D --> E{Tool call required?}
    E -->|No| F[Final Response]
    E -->|Yes| G[Validate Tool Arguments]
    G --> H[Shared Python Tool]
    H --> I[Guardrails]
    I --> J[Commerce Service]
    J --> K[(PostgreSQL)]
    K --> L[Structured Tool Result]
    L --> C
    C --> D
    D --> F
```

The model may request a tool, but only the backend decides whether it is permitted to execute.

## 6.3 Tool Result Design

Tool outputs should contain structured information.

For example, dish search should return:

- Dish ID.
- Restaurant ID.
- Dish name.
- Price.
- Dietary classification.
- Allergen data.
- Spice level.
- Preparation time.
- Suitability or rejection reason, where useful.

Do not return unnecessary restaurant catalogues or complete database records.

---

# 7. Order Confirmation Architecture

## 7.1 Preview

The preview operation must:

1. Resolve the authenticated user.
2. Load the current cart.
3. Validate cart ownership.
4. Validate restaurant status.
5. Validate dish availability.
6. Validate dietary restrictions.
7. Validate allergens.
8. Recalculate the complete payable amount.
9. Validate budget requirements.
10. Create a short-lived confirmation record.

## 7.2 Confirmation Binding

Each confirmation must be bound to:

- User ID.
- Cart ID.
- Cart version.
- Cart snapshot hash.
- Expiry.
- Usage status.

## 7.3 Placement

The placement operation must revalidate the confirmation and current cart inside a database transaction.

The order must not be created if:

- Confirmation is missing.
- Confirmation has expired.
- Confirmation has already been used.
- Confirmation belongs to another user.
- Cart contents have changed.
- Price has changed.
- A dish is unavailable.
- Restaurant is closed.
- A safety restriction is violated.

## 7.4 Additional Confirmation Above ₹2,000

Orders exceeding ₹2,000 require an additional explicit confirmation.

The confirmation process must be represented in backend state and must not rely on the LLM merely interpreting a previous response.

---

# 8. Data Flow and Interface Boundaries

| Source | Destination | Interface |
|---|---|---|
| Next.js | FastAPI | REST / SSE |
| Next.js | Clerk | Clerk SDK |
| Genie | AI Gateway | Internal Python interface |
| AI Gateway | Supabase | Restricted prompt/config retrieval |
| AI Gateway | OpenRouter | HTTPS |
| Genie | Shared Tools | Internal Python interface |
| MCP Clients | MCP Server | Streamable HTTP |
| MCP Server | Shared Tools | Internal Python interface |
| Shared Tools | Commerce Services | Internal Python interface |
| Commerce Services | Supabase | SQLAlchemy |
| Order Simulator | Commerce Services | Internal Python interface |

The AI Gateway may retrieve prompt configuration from the database, but it must not be given unrestricted commerce data access.

---

# 9. Security Boundaries

## 9.1 Frontend Boundary

The browser must never receive:

- Database service-role credentials.
- OpenRouter secret keys.
- MCP token hashes.
- Backend signing secrets.
- Internal database connection strings.

## 9.2 AI Boundary

The LLM must never receive:

- Database credentials.
- Arbitrary database query capabilities.
- Unrestricted order-placement authority.
- Other users' private data.

## 9.3 MCP Boundary

Every tool execution must resolve a user through authenticated credentials.

Every private operation must enforce ownership.

## 9.4 Database Boundary

The database must enforce foreign keys and important integrity constraints.

Backend database credentials must be kept server-side.

Where practical, database Row Level Security can provide defense-in-depth. It does not replace application-level ownership checks.

---

# 10. Deployment Architecture

Initial deployment:

- Vercel: Next.js.
- Render: FastAPI.
- Supabase: PostgreSQL.
- OpenRouter: AI inference.
- Clerk: Authentication.

The backend must support:

- HTTPS.
- Correct CORS configuration.
- Persistent database connectivity.
- MCP Streamable HTTP.
- Background simulator execution.
- Health-check endpoint.
- Environment-specific configuration.

The application should not depend on the frontend being active for order lifecycle processing.

If the hosting environment cannot guarantee persistent background execution, a scheduled worker or external scheduler must be used.

---

# 11. Future Scalability

The architecture must allow the following components to be extracted later:

- MCP Server.
- AI Gateway.
- Order Simulator.
- Commerce API.

They should remain logically independent even when deployed together.

The initial implementation must not introduce microservice complexity prematurely.

---

# 12. Architecture Acceptance Criteria

The architecture is correctly implemented when:

1. The LLM has no direct database credentials.
2. All inference passes through the AI Gateway.
3. Prompt selection is centralized.
4. Prompt versions are managed.
5. Genie and MCP use the same commerce tool implementations.
6. Commerce services do not depend on the LLM.
7. Critical safety validation happens in Python.
8. External MCP authentication is independent of Clerk.
9. User-owned data is isolated.
10. Order confirmations are server-side and transactionally validated.
11. Conversation context is limited and authoritative data is refreshed.
12. The backend can be deployed as one application without sacrificing modularity.

**End of ARCHITECTURE.md**