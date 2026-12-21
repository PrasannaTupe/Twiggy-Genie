# Twiggy Genie — API Contract

**Version:** 1.0  
**Backend:** Python FastAPI  
**Database:** Supabase PostgreSQL  
**Authentication:** Clerk JWT and evaluation/MCP bearer tokens

## 1. Purpose

This document defines the REST API contract between the Next.js frontend and the FastAPI backend.

The API is responsible for:
- Authentication and user profile access.
- Restaurant and dish discovery.
- Cart management.
- Order preview, placement, tracking and cancellation.
- Genie chat and streaming responses.
- Evaluation user token generation.

All business logic and database access remain in the backend. The frontend must not directly access privileged Supabase operations or call OpenRouter.

## 2. API conventions

### Base URL

Development:

`http://localhost:8000`

API prefix:

`/api`

MCP endpoint:

`/mcp`

### Request format

- Content type: `application/json`
- Character encoding: UTF-8
- Monetary values: INR, represented as JSON numbers.
- IDs: preserve dataset IDs as strings.
- Timestamps: ISO 8601 UTC strings.

### Standard success response

```json
{
  "success": true,
  "data": {},
  "error": null
}
```

### Standard error response

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The supplied request is invalid.",
    "details": {}
  }
}
```

Use appropriate HTTP status codes. Do not return internal exception details, database credentials, provider secrets, or stack traces.

## 3. Authentication

### 3.1 Clerk authentication

The frontend obtains a Clerk session JWT and sends it with protected requests:

`Authorization: Bearer <clerk_jwt>`

The backend validates the JWT and resolves the associated internal `users.id`.

### 3.2 Evaluation authentication

The evaluation endpoint issues a bearer token for a fresh evaluation user.

Subsequent requests use:

`Authorization: Bearer <evaluation_token>`

The backend resolves the token hash to its internal user.

### 3.3 Identity rules

- Never accept `user_id` from an AI tool argument as the authenticated identity.
- Never trust a frontend-supplied user ID for ownership checks.
- Resolve the user from the validated authentication credential.
- Evaluation tokens and MCP tokens must be independently scoped and revocable.
- Public endpoints should be limited to health checks and the explicitly required evaluation-token endpoint.

## 4. Endpoint specifications

### 4.1 Health check

`GET /api/health`

Authentication: Not required.

Example response:

```json
{
  "success": true,
  "data": {
    "status": "healthy"
  },
  "error": null
}
```

Do not expose secrets, database connection strings or infrastructure details.

### 4.2 Evaluation token

`POST /api/eval/token`

Authentication: Not required; rate limiting and abuse protection required.

Request:

```json
{
  "profile": {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 300
  }
}
```

Supported diet values:
- `veg`
- `jain`
- `eggetarian`
- `nonveg`

Response:

```json
{
  "success": true,
  "data": {
    "token": "<bearer-token>",
    "token_type": "Bearer",
    "user_id": "<internal-user-id>"
  },
  "error": null
}
```

Requirements:

- Create a fresh isolated evaluation user for each successful request.
- Create its corresponding profile.
- Store only a secure hash of the issued token.
- Return the raw token only once.
- Map `budget` to `user_profiles.default_budget`.
- Validate the profile before creating the user.
- Configure a token expiry suitable for the evaluation run.
- Do not reuse a previous evaluation user's cart or conversation.

### 4.3 Current user profile

`GET /api/profile`

Authentication: Required.

Returns the authenticated user's profile, including diet, allergens, city, budget and available delivery information.

`PATCH /api/profile`

Authentication: Required.

Example request:

```json
{
  "diet": "veg",
  "allergens": ["peanut", "shellfish"],
  "city": "Bengaluru",
  "default_budget": 500,
  "delivery_address": "Example delivery address",
  "delivery_lat": 13.04,
  "delivery_lng": 77.61
}
```

Only explicitly supplied fields are updated. Validate coordinates, diet values, and allergen values.

Changing a profile must not silently alter an already placed order.

### 4.4 Restaurant discovery

`GET /api/restaurants`

Authentication: Required.

Query parameters:

| Parameter | Type | Description |
|---|---|---|
| `city` | string | Filter by city |
| `cuisine` | string | Filter by cuisine |
| `min_rating` | number | Minimum restaurant rating |
| `price_band` | integer | Price band from 1 to 4 |
| `page` | integer | Page number |
| `page_size` | integer | Results per page |

Example:

`GET /api/restaurants?city=Bengaluru&cuisine=South%20Indian`

Response data:

```json
{
  "items": [
    {
      "id": "R001",
      "name": "Chaat Hub 1",
      "city": "Bengaluru",
      "cuisine": "South Indian",
      "description": "South Indian favourites in Bengaluru, cooked fresh.",
      "lat": 13.04221,
      "lng": 77.61355,
      "rating": 4.7,
      "open_hours": "10:00-23:00",
      "is_open": true,
      "price_band": 2
    }
  ],
  "page": 1,
  "page_size": 20,
  "total": 1
}
```

`GET /api/restaurants/{restaurant_id}`

Authentication: Required.

Returns restaurant details using the original dataset ID.

### 4.5 Menu discovery

`GET /api/restaurants/{restaurant_id}/menu`

Authentication: Required.

Optional query parameters:

- `veg_type`
- `jain_friendly`
- `max_price`
- `max_spice_level`
- `page`
- `page_size`

Example:

`GET /api/restaurants/R001/menu`

Response data:

```json
{
  "restaurant_id": "R001",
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
  ],
  "page": 1,
  "page_size": 25,
  "total": 25
}
```

The example illustrates response structure; actual values must come from the imported dataset.

`GET /api/dishes`

Authentication: Required.

Supports dish discovery across restaurants using query parameters such as `q`, `city`, `cuisine`, `veg_type`, `max_price`, `min_rating` and pagination.

The backend must apply the authenticated user's profile restrictions when returning recommendations. A general catalogue endpoint must not be interpreted as a guarantee that every returned dish is safe for that user.

### 4.6 Cart

`GET /api/cart`

Authentication: Required.

Returns the authenticated user's active cart and its items.

Example response data:

```json
{
  "id": "<cart-uuid>",
  "restaurant_id": "R001",
  "items": [
    {
      "cart_item_id": "<item-uuid>",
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
```

If no active cart exists, return an empty cart representation or `data: null` consistently.

`POST /api/cart/items`

Authentication: Required.

Request:

```json
{
  "dish_id": "D0001",
  "quantity": 1
}
```

Rules:

- Quantity must be a positive integer.
- Dish must exist and be available.
- Dish must belong to an open, orderable restaurant.
- Dish must satisfy the user's diet and allergen restrictions.
- A cart can contain dishes from only one restaurant.
- A dish from another restaurant must not silently replace the current cart.
- Return a clear conflict response if the user must first clear the existing cart.

`PATCH /api/cart/items/{cart_item_id}`

Authentication: Required.

Request:

```json
{
  "quantity": 2
}
```

A quantity of zero is not accepted; use the DELETE endpoint to remove an item.

`DELETE /api/cart/items/{cart_item_id}`

Authentication: Required.

Removes the specified item after checking ownership.

`DELETE /api/cart`

Authentication: Required.

Clears the authenticated user's active cart.

Every successful cart mutation increments its version.

### 4.7 Order preview

`POST /api/orders/preview`

Authentication: Required.

Request:

```json
{}
```

The backend uses the authenticated user's active cart and saved delivery information.

Response data:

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

The amounts and ETA above are illustrative, not fixed values.

Requirements:

- Cart must not be empty.
- Restaurant must be orderable.
- All dishes must remain available.
- Prices must be revalidated.
- User restrictions must be revalidated.
- Delivery address and coordinates must be available to calculate the dataset-defined ETA.
- The confirmation must be bound to the authenticated user, cart, cart version and cart snapshot.
- Confirmation must expire and be single-use.
- If the total exceeds ₹2,000, return `requires_additional_confirmation: true`.
- Do not place an order during preview.

If delivery coordinates are missing, request the required delivery information rather than inventing an ETA.

### 4.8 Place order

`POST /api/orders/place`

Authentication: Required.

Request:

```json
{
  "confirmation_id": "<opaque-random-id>",
  "user_confirmed": true,
  "high_value_confirmed": false
}
```

`user_confirmed` is an explicit confirmation attestation from the calling application. The Genie frontend/orchestrator must only submit it after receiving an affirmative user response. It is not independent cryptographic proof of human consent.

For orders above ₹2,000, `high_value_confirmed` must also be true, and the Genie application must obtain a separate explicit confirmation.

Response data:

```json
{
  "order_id": "<order-uuid>",
  "status": "PLACED",
  "total": 373,
  "eta_minutes": 30,
  "placed_at": "2026-12-21T12:15:00Z"
}
```

Requirements:

- Validate confirmation ownership, expiry and single-use status.
- Validate cart version and snapshot.
- Revalidate availability, restaurant operating status, prices, diet and allergens.
- Enforce the ₹2,000 additional-confirmation requirement.
- Consume the confirmation and create the order transactionally.
- Prevent duplicate placement from repeated requests.
- Do not accept an order if the restaurant is closed or unavailable.

The initial project uses simulated payment/order processing. No real payment gateway is implied.

### 4.9 Order tracking

`GET /api/orders`

Authentication: Required.

Returns the authenticated user's orders, with pagination.

`GET /api/orders/{order_id}`

Authentication: Required.

Returns order details, items, current status, ETA and status history. Verify that the order belongs to the authenticated user.

### 4.10 Cancel order

`POST /api/orders/{order_id}/cancel`

Authentication: Required.

Request:

```json
{
  "reason": "Changed my mind"
}
```

Cancellation is allowed only for eligible order statuses according to the backend order lifecycle policy.

Response data:

```json
{
  "order_id": "<order-uuid>",
  "status": "CANCELLED",
  "cancelled_at": "2026-12-21T12:20:00Z"
}
```

## 5. Genie chat API

### 5.1 Send a chat message

`POST /api/chat/stream`

Authentication: Required.

Request:

```json
{
  "conversation_id": null,
  "message": "Find me a spicy vegetarian meal under 300 rupees.",
  "stream": true
}
```

If `conversation_id` is null, create a conversation. Otherwise verify ownership before continuing it.

Response content type:

`text/event-stream`

### 5.2 Streaming event contract

Events use Server-Sent Events (SSE).

Example:

```text
event: message_start
data: {"conversation_id":"<conversation-uuid>"}

event: assistant_delta
data: {"text":"I will look for suitable dishes."}

event: tool_call
data: {"tool_name":"search_dishes","arguments":{"query":"spicy vegetarian"}}

event: tool_result
data: {"tool_name":"search_dishes","success":true,"result":{"items":[]}}

event: assistant_delta
data: {"text":"I found some options."}

event: done
data: {"message_id":"<message-uuid>"}
```

Supported events:

| Event | Purpose |
|---|---|
| `message_start` | Start of assistant response |
| `assistant_delta` | Incremental assistant text |
| `tool_call` | Tool invocation information |
| `tool_result` | Tool execution result |
| `cart_updated` | Updated cart information |
| `order_updated` | Updated order information |
| `done` | Completed response |
| `error` | Recoverable or terminal error |

Requirements:

- Stream text as it becomes available.
- Show tool calls and results in the Genie interface.
- Do not expose internal secrets, private prompts or hidden reasoning.
- Do not display fabricated tool results.
- A tool result must be emitted only after the backend tool has executed.
- Save conversation messages and relevant tool metadata.
- Handle client disconnects without leaving incomplete orders or confirmations.

### 5.3 Conversation history

`GET /api/conversations`

Authentication: Required.

Returns the user's conversations.

`GET /api/conversations/{conversation_id}/messages`

Authentication: Required.

Returns messages after verifying conversation ownership.

## 6. HTTP status codes

| Status | Meaning |
|---|---|
| `200` | Successful request |
| `201` | Resource created |
| `400` | Invalid request |
| `401` | Missing or invalid authentication |
| `403` | Authenticated but not authorized |
| `404` | Resource not found |
| `409` | State conflict, such as changed cart or closed restaurant |
| `422` | Request validation failure |
| `429` | Rate limit exceeded |
| `500` | Unexpected backend error |
| `502` | Upstream AI provider failure |
| `503` | Temporarily unavailable service |

## 7. Standard application error codes

Use stable error codes independent of the HTTP status:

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
- `AI_PROVIDER_ERROR`
- `INTERNAL_ERROR`

## 8. API implementation rules

- FastAPI route handlers must remain thin.
- Business logic belongs in service/tool modules.
- Use Pydantic request and response models.
- Validate all input at the API boundary.
- Use database transactions for order placement.
- Use ownership checks for every user-specific resource.
- Keep the API contract synchronized with the MCP tool contract.
- The frontend must use backend APIs rather than privileged database access.
- Never send the entire database or complete dataset to the LLM.
- All API operations must enforce backend guardrails even when called outside the Genie chat interface.