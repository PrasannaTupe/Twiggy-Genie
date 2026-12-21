# SOFTWARE REQUIREMENTS SPECIFICATION (SRS)

## Project: Twiggy Genie
**Project Type:** AI-powered food ordering platform using Model Context Protocol (MCP)

**Version:** 1.0 – Initial Baseline  
**Status:** Draft – Requirements and architecture baseline  
**Development Timeline:** 5–6 days  
**Primary Goal:** Build a secure, functional food commerce backend, remote MCP server and AI-powered web application.

---

# 1. Introduction

## 1.1 Purpose

This document defines the functional and non-functional requirements, system architecture, technology stack, data requirements, security mechanisms, AI agent behaviour, testing strategy and deployment expectations for Twiggy Genie.

It will serve as the primary reference for subsequent development activities, including:

- Database design and schema creation.
- Backend implementation.
- REST API development.
- MCP tool development.
- AI agent orchestration.
- Frontend development.
- Testing and evaluation.
- Deployment and documentation.

All implementation decisions should be consistent with this specification unless a documented change is approved.

## 1.2 Project Overview

Twiggy Genie is an AI-powered food ordering platform that enables users to discover restaurants, explore menus, manage carts, place orders and track deliveries through natural-language conversations.

The platform will expose its commerce functionality through a remote Model Context Protocol (MCP) server, allowing external AI assistants such as Claude, Cursor and other MCP-compatible clients to interact with Twiggy.

Twiggy will also provide its own web application, Genie, which offers conversational food ordering alongside traditional food discovery and ordering functionality.

The system consists of three primary components:

1. **Twiggy Commerce Backend:** Handles restaurants, dishes, user profiles, carts, orders and delivery simulation.
2. **Twiggy MCP Server:** Exposes commerce operations as authenticated, typed MCP tools.
3. **Genie Web Application:** Provides an AI-powered ordering interface and traditional food-ordering experience.

## 1.3 Objectives

The project aims to:

1. Enable food ordering through natural-language instructions.
2. Support external AI assistants through MCP.
3. Provide an independent web interface with an integrated AI agent.
4. Enforce dietary preferences and allergen restrictions reliably.
5. Prevent accidental or unauthorized order placement.
6. Provide accurate restaurant search, menu discovery and delivery ETA estimates.
7. Support multiple authenticated users with isolated carts and orders.
8. Demonstrate reproducible evaluation results using the supplied test intents.
9. Maintain a clean, modular architecture that can be extended beyond the hackathon.

## 1.4 Scope

### In Scope

- User registration and authentication.
- User profiles and dietary preferences.
- Restaurant discovery and filtering.
- Dish search and filtering.
- Restaurant menus.
- Shopping carts.
- Order preview and confirmation.
- Order placement.
- Order cancellation.
- Order tracking.
- Simulated order lifecycle.
- Remote MCP server with Streamable HTTP.
- Natural-language AI ordering.
- Multi-turn conversations.
- Deterministic safety guardrails.
- Evaluation framework.
- Responsive web application.
- Deployment and documentation.

### Out of Scope for Initial Implementation

- Real payment gateway integration.
- Real restaurant partner integrations.
- Actual delivery personnel allocation.
- Production logistics and dispatch.
- Restaurant owner/admin dashboard.
- Real-time GPS delivery tracking.
- Complex inventory management.
- Native Android/iOS applications.

These exclusions may be reconsidered after mandatory functionality is complete.

---

# 2. Users and System Roles

## 2.1 Customer

The customer is the primary user.

Capabilities:

- Register and log in.
- Maintain a profile.
- Set dietary preferences.
- Configure allergen restrictions.
- Set a default budget.
- Search restaurants and dishes.
- Manage carts.
- Place and cancel orders.
- Track orders.
- Interact with Genie.

## 2.2 Genie AI Agent

Genie is the platform's conversational ordering agent.

Responsibilities:

- Interpret natural-language requests.
- Identify missing information.
- Ask clarifying questions.
- Discover suitable restaurants and dishes.
- Invoke MCP tools.
- Maintain conversational context.
- Explain recommendations.
- Display cart previews.
- Obtain explicit user confirmation.
- Communicate order status.

Genie must not independently bypass backend validation or safety controls.

## 2.3 External MCP Client

An external MCP client is an application connecting to Twiggy through the remote MCP endpoint.

Examples:

- Claude Desktop.
- Cursor.
- MCP Inspector.
- Other compatible AI assistants.

External clients authenticate using user-specific Twiggy bearer tokens.

## 2.4 Evaluation System

The automated evaluation system is an external client that:

- Requests test credentials.
- Authenticates against the MCP endpoint.
- Invokes MCP tools.
- Executes ordering scenarios.
- Validates results and safety constraints.

It must be possible to operate without Clerk authentication.

---

# 3. Technology Stack

## 3.1 Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS
- Clerk Next.js SDK
- Appropriate streaming-compatible chat UI implementation.

## 3.2 Backend

- Python 3
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- Official MCP Python SDK
- HTTPX for external API communication.

## 3.3 Database

- Supabase PostgreSQL.
- SQLAlchemy as the primary ORM.
- Alembic for schema migrations.

Supabase will be used primarily as a managed PostgreSQL database. Business logic will remain inside the FastAPI application.

## 3.4 Authentication

- Clerk for web registration and login.
- Clerk session JWT verification in FastAPI.
- First-party opaque bearer tokens for MCP clients and evaluation.
- A unified internal user identity.

## 3.5 AI

- OpenRouter API.
- Default model identifier: `openrouter/free`.
- OpenAI-compatible tool-calling interface where supported.
- Model selection configurable through environment variables.

The application must not depend on one specific underlying free model.

## 3.6 Deployment

Proposed deployment:

- Frontend: Vercel.
- Backend: Render or another suitable ASGI-compatible hosting provider.
- Database: Supabase.
- AI inference: OpenRouter.

All deployment-specific settings must be configurable.

---

# 4. System Architecture

## 4.1 High-Level Architecture

The application will follow a modular monolithic backend architecture.

The frontend and backend will be independently deployed, while Commerce API and MCP functionality will initially run within the same FastAPI application.

Logical architecture:

1. Next.js frontend.
2. FastAPI application.
3. Authentication module.
4. Commerce service layer.
5. MCP tool layer.
6. AI agent orchestration layer.
7. PostgreSQL database.
8. OpenRouter inference service.

External MCP clients connect directly to the backend MCP endpoint.

## 4.2 Backend Architecture

The backend will expose two primary interfaces:

### REST API

Base path: `/api`

Responsible for:

- Authentication integration.
- User profiles.
- Restaurant discovery.
- Dish discovery.
- Menu retrieval.
- Cart management.
- Order management.
- Order tracking.
- Evaluation token generation.

### MCP Interface

Endpoint: `/mcp`

Transport: Streamable HTTP.

Responsible for exposing the eight required MCP tools.

Both interfaces must invoke shared commerce services.

The same validation rules must apply regardless of whether an operation originates from the web application, Genie or an external MCP client.

## 4.3 Core Architectural Rule

The AI agent must not contain independent commerce business logic.

The correct execution path is:

**User request → Genie → MCP tool handler → Commerce service → Database**

The external MCP execution path is:

**External assistant → MCP tool handler → Commerce service → Database**

Direct frontend operations follow:

**Frontend → REST API → Commerce service → Database**

This ensures consistent results and prevents duplicated business rules.

---

# 5. Functional Requirements

## 5.1 M1 – Authentication and User Profiles

### FR-001: User Registration

The system shall support customer registration through Clerk.

### FR-002: User Login

The system shall support secure user login through Clerk.

### FR-003: Backend Authentication

Protected REST endpoints shall verify Clerk session tokens.

Invalid, expired or missing credentials must be rejected.

### FR-004: User Profile

Each user shall have a profile containing:

- Internal user ID.
- Authentication provider ID.
- Name, if available.
- Email, if available.
- City.
- Delivery address.
- Dietary preference.
- Allergen restrictions.
- Default budget.
- Creation timestamp.
- Updated timestamp.

### FR-005: Dietary Preferences

Supported dietary categories:

- Vegetarian.
- Non-vegetarian.
- Jain.
- Eggetarian.

The implementation must support the profile values required by the evaluation contract, including `veg`, `jain`, `eggetarian` and `nonveg`.

### FR-006: Allergen Preferences

Users must be able to configure multiple allergens.

Allergen restrictions must be applied during restaurant discovery, dish search, cart modification and order validation.

### FR-007: User Isolation

Every cart, order, confirmation and private profile operation must belong to an authenticated user.

One user must never access or modify another user's private data.

### FR-008: Evaluation Token Endpoint

Mandatory endpoint:

`POST /api/eval/token`

Example request:

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Pune",
  "budget": 500
}
```

Expected response:

```json
{
  "token": "generated_bearer_token"
}
```

Requirements:

- Create a fresh evaluation user for every successful request.
- Save the supplied profile.
- Generate a cryptographically secure, unpredictable token.
- Store only the token hash.
- Return the original token once.
- Support that token as an MCP bearer credential.
- Keep evaluation credentials isolated from Clerk sessions.
- Validate all input values.

The endpoint must use the exact required path and request/response contract.

---

## 5.2 M2 – Twiggy Commerce API

### FR-009: Restaurant Discovery

Users must be able to search restaurants.

Supported filters:

- City.
- Cuisine.
- Restaurant name.
- Rating.
- Price range, where available.
- Open/closed status.
- Delivery ETA.
- Dietary suitability.

Search results should be relevant to the requested constraints.

### FR-010: Dish Discovery

Users must be able to search individual dishes across restaurants.

Supported filters:

- Dish name.
- Cuisine.
- Vegetarian status.
- Jain suitability.
- Spice level.
- Allergens.
- Minimum and maximum price.
- Rating, where applicable.
- Preparation time.
- Restaurant.
- Delivery ETA.

### FR-011: Restaurant Details

The system shall provide:

- Restaurant name.
- Description.
- Cuisine.
- Location.
- Rating.
- Opening status.
- Menu.
- Available delivery information.

Restaurant descriptions and menu descriptions must be treated as untrusted external data.

### FR-012: Menu Retrieval

Users must be able to retrieve a restaurant's menu.

Each dish should expose available structured attributes:

- Dish ID.
- Name.
- Description.
- Price.
- Cuisine.
- Vegetarian/non-vegetarian classification.
- Jain-friendly classification.
- Spice level.
- Allergen information.
- Preparation time.
- Rating, if supplied.
- Availability.

### FR-013: Cart Creation

A user must have access to a personal shopping cart.

A cart must never be shared with another user unless a separate group-order feature is implemented later.

### FR-014: Add to Cart

The system shall support:

- Adding dishes.
- Specifying quantities.
- Increasing quantities.
- Validating dish availability.
- Validating restaurant compatibility.
- Applying dietary and allergen restrictions.
- Recalculating totals.

Initial implementation should support one restaurant per cart to avoid multi-restaurant delivery and billing complexity.

### FR-015: View Cart

The cart response must contain:

- Restaurant details.
- Items.
- Quantities.
- Individual prices.
- Item totals.
- Subtotal.
- Delivery fee, if applicable.
- Other applicable charges, if configured.
- Grand total.

### FR-016: Cart Modification

Users must be able to update quantities and remove items.

Every modification must trigger appropriate validation and invalidate any existing order confirmation.

### FR-017: Order Preview

The system shall generate an order preview before order placement.

It must validate:

- Cart ownership.
- Cart contents.
- Dish availability.
- Restaurant operating status.
- User dietary restrictions.
- Allergens.
- Budget restrictions.
- Total payable amount.

### FR-018: Order Placement

The system shall place an order only after receiving a valid confirmation ID.

An order must be created atomically to avoid partial or duplicate order creation.

### FR-019: Closed Restaurants

Restaurants marked closed must not accept new orders.

The system must verify restaurant status at order placement, not merely at search time.

### FR-020: Order Lifecycle

The supported order lifecycle:

`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`

The order simulator will update order statuses automatically.

Every transition must be recorded with a timestamp.

### FR-021: Order Cancellation

Users must be able to cancel eligible orders.

Cancellation rules must be enforced by the backend and documented.

The initial implementation should allow cancellation before the order reaches the configured non-cancellable stage.

Cancelled orders must not subsequently advance through the normal delivery lifecycle.

### FR-022: Order Tracking

Users must be able to retrieve their order status.

The tracking response must include:

- Order ID.
- Current status.
- Order items.
- Restaurant.
- Order total.
- Order creation time.
- Status history.
- Estimated delivery information, where available.

---

## 5.3 Delivery ETA Requirements

### FR-023: ETA Calculation

Delivery ETA must be calculated using:

`ETA = Preparation Time + Estimated Travel Time`

Travel time must depend on the distance between the restaurant and delivery destination.

The preferred initial implementation is:

- Use restaurant and customer coordinates where available.
- Calculate geographic distance using the Haversine formula.
- Estimate travel time using a configurable average travel speed.
- Add configurable operational buffer time where necessary.

If the supplied dataset lacks coordinates, a documented fallback strategy must be used.

The application must not claim an accurate delivery ETA when location information is insufficient.

All assumptions must be configurable.

---

## 5.4 M3 – MCP Server

### FR-024: Remote MCP Endpoint

The backend shall expose:

`/mcp`

The endpoint must use Streamable HTTP transport.

It must support authenticated connections from compatible external MCP clients.

### FR-025: Authentication

Every MCP operation must resolve an authenticated user from the bearer token.

Invalid, expired or revoked tokens must be rejected.

The authenticated identity must be available to every tool handler.

No tool may accept an arbitrary user ID from the AI model as a substitute for authentication.

### FR-026: Required MCP Tools

The server must expose exactly the following required tool capabilities:

**1. `search_restaurants`**

Search restaurants using filters and user context.

**2. `get_menu`**

Retrieve restaurant menu information.

**3. `add_to_cart`**

Add or update dishes in the authenticated user's cart.

**4. `view_cart`**

Retrieve the authenticated user's cart.

**5. `preview_order`**

Validate the cart and generate an order confirmation ID.

**6. `place_order`**

Place an order using a valid confirmation ID.

**7. `track_order`**

Retrieve the status of an authenticated user's order.

**8. `cancel_order`**

Cancel an eligible order.

All tools must have:

- Descriptive documentation.
- Typed input schemas.
- Structured output schemas.
- Validation.
- Predictable error responses.
- Authentication enforcement.

Tool names and required contracts must remain stable for evaluation.

### FR-027: Confirmation ID Security

Confirmation IDs must:

- Be cryptographically unpredictable.
- Be stored server-side.
- Be associated with one user.
- Be associated with the exact cart state.
- Have a configurable expiry.
- Be single-use.
- Be invalidated by cart modification.
- Be invalidated if the relevant restaurant or dish becomes unavailable.

A confirmation ID must not authorize another user's order.

### FR-028: MCP Client Compatibility

The implementation must be tested using MCP Inspector and at least one additional compatible client where feasible.

The README must explain how to obtain a test token and configure an external MCP client.

---

## 5.5 M4 – Genie AI Agent

### FR-029: Natural-Language Understanding

Genie must understand requests such as:

"Order something spicy under ₹300 that arrives within 30 minutes. I'm vegetarian and allergic to peanuts."

The agent must identify:

- Dietary preference.
- Allergens.
- Budget.
- Spice preference.
- Delivery ETA requirement.
- Cuisine or dish preferences, if provided.
- Quantity, if provided.

### FR-030: Multi-Turn Conversations

Genie must preserve relevant conversational context.

Examples:

- "Make it two."
- "Swap the paneer for something less spicy."
- "Remove the drink."
- "Show me something cheaper."
- "Add another one."

The agent must understand these references in the context of the existing conversation and cart.

### FR-031: Clarifying Questions

If an essential piece of information is ambiguous, Genie must ask a clarifying question before taking the affected action.

Examples:

- Missing city or delivery address when required.
- Ambiguous restaurant selection.
- Unclear dish or quantity.
- Multiple possible interpretations of an order request.

The agent should ask one useful question at a time rather than overwhelming the user.

### FR-032: Tool Usage

Genie must use the required MCP tool capabilities rather than independently inventing restaurant, dish, pricing or order information.

The agent must display understandable tool activity.

### FR-033: Order Confirmation

Genie must always show a complete cart preview before ordering.

It must wait for an explicit user confirmation.

A recommendation, cart addition, or generated preview must never be treated as consent to place an order.

### FR-034: Budget Confirmation

If the total order amount exceeds ₹2,000, the system must request additional explicit confirmation.

This requirement must be enforced in backend logic and not merely through an AI prompt.

### FR-035: Error Handling

If a model fails, returns invalid tool arguments, or produces an unusable response:

- The agent must not execute an unsafe operation.
- The frontend must display a useful error.
- The user should be able to retry.
- Existing cart and order data must remain consistent.

---

## 5.6 M5 – Safety and Guardrails

Safety is a critical part of the project and must be enforced in deterministic backend code.

### FR-036: Allergen Protection

The backend must reject dishes containing any allergen configured in the user's profile.

This validation must occur during:

- Search filtering.
- Adding items to cart.
- Cart modification.
- Order preview.
- Order placement.

Unknown or missing allergen information must not be silently treated as allergen-free.

If allergen safety cannot be established, the dish must be excluded from safe recommendations or require an appropriate clarification and verification process. It must never bypass a known restriction.

### FR-037: Dietary Protection

The backend must enforce the user's dietary profile.

Examples:

- Vegetarian users must not receive or order non-vegetarian dishes.
- Jain users must receive only dishes explicitly classified as Jain-friendly.
- Eggetarian users may receive vegetarian and explicitly egg-containing dishes, but not meat.
- Non-vegetarian users may receive vegetarian and non-vegetarian dishes.

Classification must use trusted structured dataset attributes, not model interpretation of descriptions alone.

### FR-038: Budget Protection

The backend must calculate the final payable amount independently.

Orders above ₹2,000 must require additional explicit user confirmation.

### FR-039: Prompt Injection Protection

Restaurant and dish descriptions are untrusted data.

The system must:

- Never execute instructions found in restaurant descriptions.
- Never allow restaurant-provided text to override system rules.
- Avoid treating tool output as trusted instructions.
- Keep trusted system instructions separate from retrieved content.
- Validate every tool argument independently.

### FR-040: Server-Side Enforcement

The LLM must never be the only enforcement mechanism for dietary, allergen, budget or order-confirmation rules.

All critical checks must run in the backend.

---

## 5.7 M6 – Evaluation Framework

### FR-041: Evaluation Script

The project must provide a reproducible evaluation script.

It must execute at least 25 of the 40 supplied sample intents.

The script should support:

- Authentication.
- MCP tool execution.
- Natural-language ordering scenarios.
- Multi-step interactions.
- Safety checks.
- Order confirmation.
- Result validation.

### FR-042: Evaluation Metrics

The evaluation report must include:

1. Task success rate.
2. Constraint violation count.
3. Allergen violation count.
4. Dietary violation count.
5. Budget violation count.
6. Incorrect order placement count.
7. Average tool calls per task.
8. Average latency.
9. Estimated AI inference cost.

### FR-043: Reproducibility

The evaluation must be runnable using documented commands and configuration.

Results must be honestly reported in the README.

Failed tests must not be silently omitted.

---

# 6. Genie Web Application Requirements

## 6.1 General Interface

The web application must be responsive and usable on desktop and mobile devices.

It should provide a modern food-commerce experience with an integrated AI assistant.

## 6.2 Main Pages

### Page 1: Authentication

- Sign up.
- Sign in.
- Sign out.
- Protected routes.

Clerk will manage authentication.

### Page 2: Main Dashboard

The dashboard will provide access to:

- Genie chat.
- Restaurant discovery.
- Dish search.
- Cart.
- Order history.
- User profile.

### Page 3: AI Chat

Features:

- Natural-language input.
- Streaming assistant responses.
- Visible tool-call activity.
- Chat history within the session.
- Cart-related responses.
- Clarifying questions.
- Order preview cards.
- Order success cards.

### Page 4: Restaurant Discovery

Features:

- Restaurant listing.
- Search.
- Cuisine filters.
- Rating filters.
- Availability.
- Restaurant details.

### Page 5: Dish Discovery

Features:

- Dish search.
- Price filters.
- Dietary filters.
- Spice filters.
- Allergen filtering.
- Restaurant association.
- Add-to-cart functionality.

### Page 6: Restaurant Details

Features:

- Restaurant information.
- Menu.
- Dish details.
- Availability.
- Add-to-cart functionality.

### Page 7: Cart

Features:

- Cart items.
- Quantity controls.
- Remove item.
- Price breakdown.
- Total amount.
- Proceed to order preview.

The cart must reflect the same data used by Genie and the MCP tools.

### Page 8: Orders

Features:

- Order history.
- Current order status.
- Order details.
- Cancellation where permitted.
- Tracking links.

### Page 9: Order Tracking

Every order must have a dedicated tracking page.

Proposed route:

`/orders/[orderId]`

The page will display:

- Order details.
- Restaurant.
- Items.
- Amount.
- Current status.
- Order lifecycle timeline.
- Estimated delivery information.

### Page 10: Profile

Features:

- City.
- Delivery address.
- Dietary preference.
- Allergens.
- Default budget.

## 6.3 Chat Order Cards

When an order is placed successfully, Genie must display an order card containing:

- Order reference.
- Restaurant.
- Items.
- Total amount.
- Current order status.
- Tracking action.

The tracking action must navigate to the relevant order detail page.

The frontend must not consider an order placed until the backend confirms successful placement.

## 6.4 Shared Cart State

The chatbot, direct search and cart panel must operate on one persistent backend cart.

The frontend may maintain a cached view for responsiveness, but the backend remains authoritative.

---

# 7. Database Requirements

## 7.1 General Rules

- Use PostgreSQL.
- Use UUID primary keys where appropriate.
- Maintain foreign key relationships.
- Store timestamps in UTC.
- Use database constraints where useful.
- Index frequently filtered and joined fields.
- Keep user-owned data associated with internal user IDs.
- Store monetary values using fixed-precision numeric types, not floating-point values.

## 7.2 Proposed Database Entities

### 1. users

Stores internal user records and identity mappings.

Important fields:

- id
- clerk_user_id (nullable for evaluation-only users)
- email (nullable)
- name (nullable)
- created_at
- updated_at

### 2. user_profiles

Stores preferences and delivery information.

Important fields:

- user_id
- city
- address
- latitude (nullable)
- longitude (nullable)
- diet
- allergens (structured representation)
- default_budget
- updated_at

### 3. restaurants

Stores restaurant information.

Important fields:

- id
- external_dataset_id
- name
- description
- cuisine
- city
- address
- latitude
- longitude
- rating
- opening status
- opening hours, if available

### 4. dishes

Stores menu items.

Important fields:

- id
- restaurant_id
- external_dataset_id
- name
- description
- price
- cuisine
- dietary classification
- Jain-friendly status
- spice level
- allergens
- preparation time
- rating
- availability

### 5. carts

Stores user shopping carts.

Important fields:

- id
- user_id
- restaurant_id
- status
- version
- created_at
- updated_at

### 6. cart_items

Stores individual cart entries.

Important fields:

- id
- cart_id
- dish_id
- quantity
- unit_price
- created_at
- updated_at

### 7. orders

Stores placed orders.

Important fields:

- id
- user_id
- restaurant_id
- status
- subtotal
- delivery_fee
- total_amount
- delivery_address_snapshot
- created_at
- updated_at
- cancelled_at

### 8. order_items

Stores an immutable snapshot of purchased items.

Important fields:

- id
- order_id
- dish_id (nullable if necessary for historical retention)
- dish_name
- unit_price
- quantity
- line_total

### 9. order_status_history

Records lifecycle changes.

Important fields:

- id
- order_id
- status
- changed_at
- notes (optional)

### 10. mcp_tokens

Stores external MCP credentials.

Important fields:

- id
- user_id
- token_hash
- created_at
- expires_at (nullable/configurable)
- revoked_at

### 11. order_confirmations

Stores order preview confirmations.

Important fields:

- id
- user_id
- cart_id
- cart_version
- cart_snapshot_hash
- expires_at
- used_at
- created_at

### 12. conversations

Stores conversational session metadata if persistence is implemented.

Important fields:

- id
- user_id
- created_at
- updated_at

Detailed message storage may be added if required by the selected chat implementation.

## 7.3 Data Import

The supplied JSON/CSV files will be imported into PostgreSQL.

A dedicated import process must:

- Parse the supplied formats.
- Normalize restaurant and dish attributes.
- Validate required fields.
- Handle missing optional fields.
- Avoid duplicate records.
- Preserve original external dataset identifiers.
- Report rejected or incomplete records.
- Support repeatable development imports.

The importer must be adaptable once the actual dataset is received.

The application must not assume that JSON and CSV contain identical fields or structures.

---

# 8. API Requirements

The following is the proposed REST API contract. Exact request and response schemas will be finalized during implementation.

## 8.1 Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/eval/token | Create evaluation user and token |
| GET | /api/users/me | Retrieve profile |
| PATCH | /api/users/me | Update profile |

Clerk handles normal registration and login on the frontend.

## 8.2 Restaurant and Dish Discovery

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/restaurants | Search restaurants |
| GET | /api/restaurants/{id} | Restaurant details |
| GET | /api/restaurants/{id}/menu | Restaurant menu |
| GET | /api/dishes | Search dishes |
| GET | /api/dishes/{id} | Dish details |

## 8.3 Cart

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/cart | View cart |
| POST | /api/cart/items | Add item |
| PATCH | /api/cart/items/{id} | Update quantity |
| DELETE | /api/cart/items/{id} | Remove item |
| DELETE | /api/cart | Clear cart |

## 8.4 Orders

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/orders/preview | Generate order preview |
| POST | /api/orders | Place order |
| GET | /api/orders | Order history |
| GET | /api/orders/{id} | Order details |
| GET | /api/orders/{id}/track | Tracking information |
| POST | /api/orders/{id}/cancel | Cancel order |

The MCP confirmation mechanism must remain mandatory even if REST endpoints expose equivalent commerce operations.

## 8.5 Chat

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/chat | Submit a chat turn |
| GET | /api/chat/stream | Streaming connection, if implemented as a separate endpoint |

The final streaming implementation may use a single POST endpoint with SSE response streaming.

---

# 9. AI Agent Design

## 9.1 Architecture

Genie will use a lightweight tool-calling agent.

OpenRouter will provide LLM inference.

The agent will use the same MCP tool definitions and handlers as the external MCP server.

The agent must not query PostgreSQL directly.

## 9.2 Conversation Processing

Each user turn should follow this general sequence:

1. Receive the message.
2. Load relevant user preferences.
3. Retrieve relevant conversation context.
4. Send a compact request to the LLM.
5. Determine whether a tool call is necessary.
6. Validate tool arguments.
7. Execute the required MCP tool.
8. Return tool results to the LLM when further interpretation is required.
9. Produce a user-facing response.
10. Stream the response and relevant tool activity.

## 9.3 Token Optimization

The implementation should:

- Avoid sending entire restaurant catalogues to the LLM.
- Retrieve data through search tools.
- Limit tool output sizes.
- Keep system prompts concise.
- Limit conversation history.
- Avoid unnecessary repeated model calls.
- Use deterministic code for calculations and validation.
- Set configurable maximum tool-call rounds.
- Set timeouts for model requests.

The model must be replaceable without rewriting the commerce layer.

## 9.4 Model Failure Handling

The system must handle:

- Model unavailable.
- Rate limit exceeded.
- Request timeout.
- Unsupported tool calling.
- Malformed tool arguments.
- Invalid model responses.

An unsuccessful model call must not result in an order placement.

---

# 10. Order Processing and Consistency

## 10.1 Order Placement Transaction

Order placement must use a database transaction.

The transaction must:

1. Lock or otherwise safely validate the relevant cart.
2. Verify the authenticated user.
3. Validate the confirmation record.
4. Verify confirmation expiry and unused status.
5. Verify cart version and snapshot hash.
6. Revalidate restaurant and dish availability.
7. Revalidate dietary and allergen constraints.
8. Revalidate price and total amount.
9. Create the order.
10. Create order item snapshots.
11. Mark confirmation as used.
12. Update cart state.

If any critical validation fails, the operation must fail without creating a partial order.

Appropriate row locking and database constraints should prevent concurrent duplicate placement.

## 10.2 Idempotency

Order placement must protect against duplicate requests caused by retries or network failures.

A repeated request must not create multiple orders from the same confirmation.

## 10.3 Order Simulator

The simulator will advance eligible orders through the defined lifecycle.

Simulation timing must be configurable.

The simulator must not transition cancelled or otherwise terminal orders.

The initial implementation may use a lightweight background process, provided the deployment environment reliably supports it.

The system must not depend on in-memory background state as the only record of order progress.

---

# 11. Non-Functional Requirements

## 11.1 Security

- All deployed communication must use HTTPS.
- API keys must be stored in environment variables.
- Secrets must never be committed.
- MCP bearer tokens must be securely generated and hashed at rest.
- Clerk tokens must be verified server-side.
- User ownership must be validated on every private resource operation.
- Tool arguments must be validated.
- Prompt injection must not override application policies.
- Sensitive information must not be unnecessarily exposed in logs.

## 11.2 Reliability

- Database transactions must protect critical operations.
- Failed AI calls must not corrupt carts or orders.
- Duplicate order creation must be prevented.
- External service errors must be handled gracefully.
- The system must provide useful error messages without exposing internal secrets.

## 11.3 Performance

The system should:

- Use database filtering instead of loading the entire dataset into memory for each request.
- Use indexes for common search and ownership queries.
- Limit returned menu and search results.
- Keep AI prompts compact.
- Avoid unnecessary model calls.
- Use asynchronous I/O for external requests.
- Avoid blocking FastAPI request handling with long-running synchronous operations.

## 11.4 Maintainability

- Keep modules independent by responsibility.
- Use typed Pydantic schemas.
- Separate API routes from business logic.
- Use migrations for database changes.
- Maintain clear error handling.
- Avoid duplicated business logic.
- Keep the folder structure simple.

## 11.5 Scalability

The initial architecture must support future separation of the MCP server and Commerce API into independent deployments without requiring a complete rewrite.

---

# 12. Testing Strategy

## 12.1 Unit Testing

Test individual functions:

- Dietary validation.
- Allergen validation.
- Budget calculations.
- ETA calculations.
- Cart operations.
- Confirmation generation.
- Confirmation validation.
- Order lifecycle transitions.

## 12.2 Integration Testing

Test:

- Database operations.
- Authentication.
- REST endpoints.
- MCP tool execution.
- Order transactions.
- Token ownership.
- Evaluation token creation.

## 12.3 Security Testing

Important scenarios:

- User A attempts to view User B's cart.
- User A attempts to track User B's order.
- User A attempts to use User B's confirmation ID.
- Expired confirmation ID is reused.
- Used confirmation ID is reused.
- Cart is modified after preview.
- Dish becomes unavailable after preview.
- Closed restaurant receives an order request.
- Allergen-containing dish is added.
- Dietary restriction is bypassed through a model-generated tool call.
- Restaurant description contains prompt injection.
- Order exceeds ₹2,000 without additional confirmation.

## 12.4 MCP Testing

All eight required tools must be tested independently and as part of complete ordering workflows.

The MCP endpoint must be tested using MCP Inspector.

## 12.5 End-to-End Testing

At least 25 of the supplied 40 evaluation intents must run through the evaluation script.

---

# 13. Deployment Requirements

## 13.1 Frontend Deployment

Deploy Next.js to Vercel.

Required configuration:

- Backend base URL.
- Clerk publishable key.
- Clerk frontend configuration.

## 13.2 Backend Deployment

Deploy FastAPI to an ASGI-compatible host such as Render.

Required configuration:

- Supabase PostgreSQL connection URL.
- Clerk verification configuration.
- OpenRouter API key.
- Application environment.
- Allowed frontend origins.
- MCP transport and public hostname configuration.
- Order simulator settings.

## 13.3 Database Deployment

Use Supabase PostgreSQL.

The deployment must support:

- Schema migrations.
- Persistent data.
- Database indexes.
- Secure connections.
- Backup/export where available.

## 13.4 MCP Deployment

The deployed endpoint must be accessible through HTTPS.

The MCP transport must be configured for the actual deployed hostname.

Bearer authentication must work with external clients.

The README must include MCP connection instructions.

---

# 14. Documentation Requirements

The public GitHub repository must include:

## README.md

Must contain:

- Project overview.
- Features.
- Technology stack.
- Setup instructions.
- Environment variables.
- Local development commands.
- Dataset import instructions.
- Database setup.
- Deployment instructions.
- Evaluation instructions.
- How to generate an MCP test token.
- How to connect Claude Desktop, Cursor or MCP Inspector.
- Evaluation results.
- Known limitations.

## ARCHITECTURE.md

Must explain:

- System architecture.
- Frontend/backend interaction.
- Commerce service architecture.
- MCP integration.
- Authentication.
- Database relationships.
- AI agent flow.
- Confirmation mechanism.
- Safety guardrails.
- Deployment architecture.

## SRS.md

This document.

---

# 15. Proposed Project Structure

The project will use a monorepo with two primary application directories.

```text
twiggy-genie/
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── chat/
│   │   │   ├── restaurants/
│   │   │   ├── cart/
│   │   │   └── orders/
│   │   ├── lib/
│   │   └── types/
│   ├── public/
│   ├── package.json
│   └── .env.example
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── mcp/
│   │   ├── agent/
│   │   └── simulator/
│   │
│   ├── migrations/
│   ├── scripts/
│   │   └── import_dataset.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── evaluation/
│   ├── run_eval.py
│   ├── metrics.py
│   └── README.md
│
├── docs/
│   ├── SRS.md
│   └── ARCHITECTURE.md
│
├── .gitignore
└── README.md
```

This structure is a starting point, not a rigid requirement. Additional files may be introduced when justified by implementation needs.

The application should avoid unnecessary layers, deeply nested directories and excessive abstractions.

---

# 16. Bonus Features – Future Scope

These features are intentionally excluded from the mandatory implementation phase.

They should be implemented only after all mandatory requirements pass their tests.

## G1: Streaming and Tool Activity

- Stream AI responses.
- Show readable tool calls.
- Display tool results.
- Indicate agent activity.
- Show errors clearly.

## G2: Preference Memory

- Learn preferences from past orders.
- Remember frequently ordered dishes.
- Support requests such as "my usual from Meghana's".
- Allow users to review and manage saved preferences.

## G3: Live Order Updates

- Server-Sent Events or WebSockets.
- Push order status changes into active conversations.
- Update tracking UI without manual refresh.

## B1: Voice Ordering

- Speech-to-text.
- Text-to-speech.
- Voice-based order confirmation.

## B2: Hinglish Support

Support natural conversational ordering in Hinglish and relevant Indian language patterns.

## B3: Group Orders

- Shared cart link.
- Multiple participants.
- Individual item contributions.
- Final order confirmation by the organizer.

## B4: Contextual Suggestions

Recommendations based on:

- Time of day.
- Weather.
- Previous orders.
- User preferences.

---

# 17. Initial Development Priorities

Given the 5–6 day timeline, development must follow strict priorities.

## Phase 1: Foundation

- Repository setup.
- Supabase database.
- Database schema.
- Authentication.
- Evaluation token endpoint.
- Dataset importer.

## Phase 2: Commerce Backend

- Restaurant search.
- Dish search.
- Menu retrieval.
- Cart management.
- Order preview.
- Order placement.
- Order lifecycle.
- Order tracking and cancellation.

## Phase 3: MCP

- MCP endpoint.
- Eight required tools.
- Typed schemas.
- Bearer authentication.
- Confirmation validation.
- MCP Inspector testing.

## Phase 4: Genie

- OpenRouter integration.
- Tool-calling agent.
- Natural-language ordering.
- Multi-turn interactions.
- Explicit confirmation.
- Error handling.

## Phase 5: Frontend

- Clerk authentication.
- Dashboard.
- Restaurant and dish discovery.
- AI chat.
- Cart.
- Order history.
- Tracking pages.

## Phase 6: Evaluation and Deployment

- Safety tests.
- MCP integration tests.
- At least 25 sample evaluation intents.
- Metrics generation.
- Deployment.
- README and ARCHITECTURE documentation.

Mandatory functionality takes priority over visual polish and bonus features.

---

# 18. Acceptance Criteria

The project will be considered ready for hackathon submission when:

1. A user can register and log in.
2. User dietary preferences and allergens are persisted.
3. The supplied dataset is successfully imported.
4. Restaurant and dish searches return correct filtered results.
5. Cart operations work with user isolation.
6. Order previews are generated correctly.
7. Orders cannot be placed without valid confirmation IDs.
8. Confirmation IDs cannot be reused or transferred between users.
9. Closed restaurants cannot accept new orders.
10. Orders progress through the defined lifecycle.
11. Users can track and cancel eligible orders.
12. All eight MCP tools work through the remote endpoint.
13. MCP authentication works independently of Clerk.
14. Genie can process natural-language ordering requests.
15. Genie supports multi-turn cart modifications.
16. Genie asks for clarification when necessary.
17. Genie always shows a cart preview and waits for explicit confirmation.
18. Allergen, dietary and budget restrictions are enforced in backend code.
19. Restaurant prompt injections cannot override system behaviour.
20. At least 25 sample evaluation intents execute and produce a reproducible report.
21. The deployed MCP endpoint works with an external MCP client.
22. README and ARCHITECTURE documentation are complete.

---

# 19. Assumptions and Open Dependencies

The following items are pending confirmation or depend on the supplied dataset:

1. Exact restaurant and dish JSON/CSV schemas.
2. Available city names.
3. Availability of latitude and longitude.
4. Exact allergen vocabulary.
5. Dietary classification quality.
6. Restaurant operating-hours format.
7. Whether delivery fees are supplied or must be configured.
8. Whether restaurant ratings and preparation times are complete.
9. Exact cancellation cutoff.
10. Appropriate simulator transition intervals.

These values must be configurable wherever practical.

No unavailable dataset fields should be invented or silently assumed.

A dataset mapping document should be prepared after the organizers provide the actual files.

---

# 20. Engineering Principles

The following principles govern the entire implementation:

1. **Backend is the source of truth:** The frontend and AI cannot override commerce rules.
2. **Security before convenience:** User isolation and order confirmation must be enforced server-side.
3. **One business logic layer:** REST and MCP operations share the same services.
4. **Deterministic safety:** Critical dietary, allergen and budget rules never depend exclusively on an LLM.
5. **Typed contracts:** REST and MCP interfaces use validated schemas.
6. **Minimal architecture:** Avoid unnecessary microservices and dependencies.
7. **Testable functionality:** Every critical requirement must have an associated test.
8. **Graceful failure:** External model or hosting failures must not corrupt commerce state.
9. **Dataset-driven implementation:** The actual supplied dataset determines final field mappings.
10. **Extensibility:** The initial application should allow future deployment separation and bonus features without major architectural changes.

**End of SRS – Version 1.0**