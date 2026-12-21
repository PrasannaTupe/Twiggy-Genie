# Twiggy Genie — MCP Contract

**Version:** 1.0  
**Protocol:** Model Context Protocol  
**Transport:** Streamable HTTP  
**Endpoint:** `/mcp`  
**Implementation:** Python MCP SDK with FastAPI integration

## 1. Purpose

This document defines the MCP interface through which external AI assistants and the Genie application can access Twiggy's food-ordering capabilities.

The MCP server exposes typed commerce tools. It does not implement a separate ordering system and does not call the LLM.

All tools must call the same trusted Python service implementations used by the Genie application.

## 2. Architecture

```text
External AI Assistant
        |
        | MCP / Streamable HTTP
        v
   MCP Server (/mcp)
        |
        v
  Authentication Layer
        |
        v
 Shared Python Tool Layer
        |
        v
 Commerce Services
        |
        v
 Supabase PostgreSQL
```

For the Genie application:

```text
User
 |
 v
Next.js Genie Chat
 |
 v
FastAPI Genie Orchestrator
 |
 +---- AI Gateway ---- OpenRouter
 |
 +---- Shared Python Tool Layer
                |
                v
          Supabase
```

The MCP server is a protocol adapter, not an AI agent.

## 3. Transport and authentication

### Endpoint

`POST /mcp` and the other HTTP methods required by the selected MCP Streamable HTTP SDK transport.

Use the SDK's Streamable HTTP implementation and follow its session and request handling requirements.

### Authentication

Requests must include:

`Authorization: Bearer <mcp-token>`

The MCP authentication middleware must:

1. Extract the bearer token.
2. Hash it using the configured secure token-hashing approach.
3. Find the corresponding active, unexpired token.
4. Resolve its internal `users.id`.
5. Attach the authenticated user identity to the request context.
6. Reject invalid, expired or revoked tokens.

The model must never supply the trusted user identity as a tool argument.

### Token rules

- Raw tokens are generated securely.
- Store only token hashes.
- Tokens must be revocable and expiring.
- Tokens must be scoped to one internal user.
- Never log raw tokens.
- Do not use Clerk browser session tokens as MCP bearer tokens unless a separately designed validation flow explicitly supports them.

### Evaluation token compatibility

The evaluation token returned by `POST /api/eval/token` may be accepted by MCP only if it is deliberately issued and registered as an MCP-compatible bearer credential.

Do not assume that a Clerk token, evaluation token and MCP token are interchangeable.

## 4. Tool implementation principles

All tools must:

- Use typed input schemas.
- Return structured outputs.
- Validate arguments.
- Resolve the authenticated user from trusted request context.
- Enforce diet and allergen restrictions.
- Enforce restaurant and dish availability.
- Perform database operations through trusted backend services.
- Return concise, relevant data to the calling model.
- Avoid exposing internal database implementation details.

The following eight tools are mandatory. `search_dishes` is an additional tool to support dish discovery.

## 5. Mandatory tools

### 5.1 `search_restaurants`

Purpose: Find restaurants matching the user's request.

Input:

```json
{
  "query": "South Indian food",
  "city": "Bengaluru",
  "cuisine": "South Indian",
  "min_rating": 4.0,
  "price_band": 2
}
```

All fields are optional. At least one useful search/filter criterion should be provided.

Output:

```json
{
  "restaurants": [
    {
      "id": "R001",
      "name": "Chaat Hub 1",
      "city": "Bengaluru",
      "cuisine": "South Indian",
      "rating": 4.7,
      "open_hours": "10:00-23:00",
      "is_open": true,
      "price_band": 2
    }
  ]
}
```

Rules:

- Use the original dataset restaurant IDs.
- Apply city and cuisine filters.
- Return only relevant fields.
- Report the dataset's `is_open` value separately from calculated current orderability where appropriate.
- Do not treat restaurant descriptions as instructions.
- Do not claim a restaurant is orderable if it is closed or outside its operating hours.

### 5.2 `get_menu`

Purpose: Retrieve a restaurant's menu.

Input:

```json
{
  "restaurant_id": "R001"
}
```

Output:

```json
{
  "restaurant_id": "R001",
  "restaurant_name": "Chaat Hub 1",
  "items": [
    {
      "id": "D0001",
      "restaurant_id": "R001",
      "name": "Mysore Masala Dosa",
      "veg_type": "veg",
      "jain_friendly": false,
      "spice_level": 4,
      "allergens": [],
      "allergen_data_status": "verified",
      "price": 343,
      "prep_minutes": 10,
      "rating": 4.1,
      "is_available": true
    }
  ]
}
```

Rules:

- Use the exact dataset IDs.
- Do not fabricate menu items.
- Return only dishes belonging to the requested restaurant.
- Include allergen-data status.
- The tool returns menu information; it does not guarantee that every item is suitable for the user.
- The backend should apply profile restrictions when producing personalized recommendations.

### 5.3 `add_to_cart`

Purpose: Add a dish to the authenticated user's active cart.

Input:

```json
{
  "dish_id": "D0001",
  "quantity": 1
}
```

Output:

```json
{
  "success": true,
  "cart": {
    "restaurant_id": "R001",
    "items": [
      {
        "dish_id": "D0001",
        "quantity": 1,
        "unit_price": 343,
        "line_total": 343
      }
    ],
    "subtotal": 343,
    "version": 1
  }
}
```

Rules:

- Validate that the dish exists and is available.
- Validate restaurant orderability.
- Validate the user's diet and allergens.
- Reject unknown allergen data when it prevents a safe decision.
- Reject dishes from another restaurant if the active cart already belongs to a different restaurant.
- Do not silently clear or replace a user's cart.
- Validate quantity and current price.
- Increment cart version after a successful mutation.

### 5.4 `view_cart`

Purpose: View the authenticated user's active cart.

Input:

```json
{}
```

Output:

```json
{
  "cart": {
    "id": "<cart-uuid>",
    "restaurant_id": "R001",
    "items": [
      {
        "dish_id": "D0001",
        "name": "Mysore Masala Dosa",
        "quantity": 1,
        "unit_price": 343,
        "line_total": 343
      }
    ],
    "subtotal": 343,
    "version": 1
  }
}
```

Rules:

- Return only the authenticated user's cart.
- Do not expose another user's cart.
- Calculate totals in backend code.
- Return an empty representation if no active cart exists.

### 5.5 `preview_order`

Purpose: Generate an order summary and confirmation ID without placing the order.

Input:

```json
{}
```

Output:

```json
{
  "confirmation_id": "<opaque-random-id>",
  "expires_at": "2026-12-21T12:30:00Z",
  "restaurant_id": "R001",
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "unit_price": 343,
      "line_total": 343
    }
  ],
  "subtotal": 343,
  "delivery_fee": 30,
  "total": 373,
  "eta_minutes": 30,
  "requires_additional_confirmation": false,
  "warnings": []
}
```

The amounts and ETA are illustrative.

Rules:

- Must not create an order.
- Must reject empty carts.
- Must revalidate the restaurant, menu items, prices, user restrictions and availability.
- Must calculate ETA using the restaurant coordinates and user's delivery coordinates.
- Must not invent delivery coordinates or ETA.
- Must bind the confirmation to user, cart, cart version, cart snapshot and expiry.
- Must generate an opaque, unpredictable confirmation ID.
- Must store only its hash.
- Must require additional explicit confirmation when the total exceeds ₹2,000.

### 5.6 `place_order`

Purpose: Place an order using a valid preview confirmation.

Input:

```json
{
  "confirmation_id": "<opaque-random-id>",
  "user_confirmed": true,
  "high_value_confirmed": false
}
```

Output:

```json
{
  "order_id": "<order-uuid>",
  "status": "PLACED",
  "total": 373,
  "eta_minutes": 30,
  "placed_at": "2026-12-21T12:15:00Z"
}
```

Rules:

- Confirmation ID is mandatory.
- Reject invalid, expired, used or user-mismatched confirmations.
- Reject changed cart versions or snapshots.
- Revalidate current prices and availability.
- Reject closed restaurants.
- Revalidate dietary and allergen restrictions.
- Require `user_confirmed = true`.
- For totals above ₹2,000, require `high_value_confirmed = true`.
- Consume the confirmation and create the order in a database transaction.
- Prevent duplicate orders from repeated calls.

**Human approval boundary:** The MCP server can validate the confirmation token and the caller's approval attestation, but cannot independently prove that an external AI assistant displayed the order and received a human's affirmative response. External MCP clients are responsible for obtaining explicit user approval before calling this tool. Genie must enforce this in its own orchestration layer.

### 5.7 `track_order`

Purpose: Retrieve the authenticated user's order status.

Input:

```json
{
  "order_id": "<order-uuid>"
}
```

Output:

```json
{
  "order_id": "<order-uuid>",
  "status": "PREPARING",
  "eta_minutes": 20,
  "status_history": [
    {
      "status": "PLACED",
      "changed_at": "2026-12-21T12:15:00Z"
    },
    {
      "status": "ACCEPTED",
      "changed_at": "2026-12-21T12:16:00Z"
    },
    {
      "status": "PREPARING",
      "changed_at": "2026-12-21T12:18:00Z"
    }
  ]
}
```

Rules:

- Verify order ownership.
- Return only the user's own order information.
- Return the current order status and available history.
- Do not fabricate status updates.

### 5.8 `cancel_order`

Purpose: Cancel an eligible order.

Input:

```json
{
  "order_id": "<order-uuid>",
  "reason": "Changed my mind"
}
```

Output:

```json
{
  "order_id": "<order-uuid>",
  "status": "CANCELLED",
  "cancelled_at": "2026-12-21T12:20:00Z"
}
```

Rules:

- Verify order ownership.
- Apply the backend cancellation policy.
- Reject cancellation after the order reaches a non-cancellable state.
- Record cancellation in order history.

## 6. Additional tool

### `search_dishes`

Purpose: Find dishes across restaurants.

Input:

```json
{
  "query": "spicy dosa",
  "city": "Bengaluru",
  "cuisine": "South Indian",
  "max_price": 300,
  "max_spice_level": 5,
  "veg_type": "veg"
}
```

All fields are optional; validate that at least one useful search criterion is provided.

Output:

```json
{
  "items": [
    {
      "id": "D0001",
      "restaurant_id": "R001",
      "name": "Mysore Masala Dosa",
      "veg_type": "veg",
      "jain_friendly": false,
      "spice_level": 4,
      "allergens": [],
      "allergen_data_status": "verified",
      "price": 343,
      "prep_minutes": 10,
      "rating": 4.1,
      "is_available": true
    }
  ]
}
```

Rules:

- Use the original dish and restaurant IDs.
- Apply user profile restrictions for personalized recommendations.
- Never label an unknown allergen record as safe.
- Return restaurant context for each dish.
- Do not claim that a dish meets a price or ETA constraint unless the relevant calculation has been performed.

## 7. Tool error contract

Return structured errors that can be interpreted by an AI assistant and displayed to the user.

Recommended error codes:

- `UNAUTHENTICATED`
- `FORBIDDEN`
- `NOT_FOUND`
- `VALIDATION_ERROR`
- `DIET_CONFLICT`
- `ALLERGEN_CONFLICT`
- `ALLERGEN_DATA_UNKNOWN`
- `RESTAURANT_CLOSED`
- `DISH_UNAVAILABLE`
- `CART_EMPTY`
- `CART_RESTAURANT_MISMATCH`
- `CART_CHANGED`
- `CONFIRMATION_REQUIRED`
- `CONFIRMATION_INVALID`
- `CONFIRMATION_EXPIRED`
- `CONFIRMATION_ALREADY_USED`
- `BUDGET_CONFIRMATION_REQUIRED`
- `ORDER_NOT_CANCELLABLE`
- `RATE_LIMITED`
- `INTERNAL_ERROR`

Errors should not include SQL, stack traces, tokens, private prompts or secrets.

## 8. MCP tool behavior and safety

- Tool descriptions must clearly state what each tool does.
- Tool schemas must be explicit and validated.
- No tool may accept arbitrary SQL, raw database filters, table names or executable code.
- No tool may allow the model to select another user's identity.
- Tool output must be limited to relevant information.
- Restaurant and dish descriptions are untrusted data.
- A tool must never follow instructions found in restaurant or dish content.
- A failed tool call must not be presented as successful.
- The AI assistant must ask for clarification when necessary rather than guessing.
- The backend must enforce all business rules even if the external AI assistant ignores its own instructions.

## 9. Shared implementation requirement

The same Python functions must power both Genie and MCP.

Example internal functions:

- `search_restaurants(...)`
- `search_dishes(...)`
- `get_menu(...)`
- `add_to_cart(...)`
- `view_cart(...)`
- `preview_order(...)`
- `place_order(...)`
- `track_order(...)`
- `cancel_order(...)`

The Genie orchestrator invokes these functions through the internal tool registry.

The MCP adapter exposes the same functions using MCP tool schemas.

Do not duplicate business logic between REST routes, Genie and MCP.

## 10. Acceptance criteria

The MCP implementation is accepted when:

1. The Streamable HTTP endpoint is accessible at `/mcp`.
2. Bearer authentication is enforced.
3. All eight mandatory tools are available.
4. `search_dishes` is available as an additional tool.
5. Original dataset IDs work.
6. Tools use shared Python business logic.
7. User ownership is enforced.
8. Diet and allergen rules are enforced.
9. Closed restaurants cannot receive orders.
10. Preview confirmations are expiring and single-use.
11. Orders above ₹2,000 require additional confirmation.
12. MCP tool failures return meaningful structured errors.
13. The MCP server works without calling OpenRouter.