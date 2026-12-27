import contextvars
import json
from typing import Any

from fastapi.security import HTTPAuthorizationCredentials
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.api.dependencies.auth import get_current_user
from app.services.tool_registry import execute_tool

# Per-request authenticated user_id (never supplied by AI arguments)
_current_user_id: contextvars.ContextVar[str] = contextvars.ContextVar(
    "mcp_current_user_id",
    default="",
)

mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    streamable_http_path="/",
    # Served on a public hostname; every request needs a bearer token.
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
)


class MCPBearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        auth_header = request.headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "Bearer token required for /mcp."},
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header.split(" ", 1)[1].strip()
        try:
            claims = get_current_user(
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
            )
            user_id = claims.get("sub", "")
            if not user_id:
                raise ValueError("Missing sub claim")
        except Exception:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or expired authentication token."},
                headers={"WWW-Authenticate": "Bearer"},
            )

        token_ctx = _current_user_id.set(str(user_id))
        try:
            return await call_next(request)
        finally:
            _current_user_id.reset(token_ctx)


async def _run(tool_name: str, arguments: dict[str, Any]) -> str:
    user_id = _current_user_id.get()
    result = await execute_tool(tool_name, arguments, user_id=user_id)
    return json.dumps(result, default=str)


# -------------------------------------------------------------------
# Exact 8 required hackathon MCP tools
# -------------------------------------------------------------------


@mcp.tool()
async def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    price_band: int | None = None,
    limit: int = 10,
    offset: int = 0,
) -> str:
    """Search restaurants using city, cuisine, open status, rating and price filters."""
    args = {
        k: v
        for k, v in {
            "city": city,
            "cuisine": cuisine,
            "is_open": is_open,
            "min_rating": min_rating,
            "price_band": price_band,
            "limit": limit,
            "offset": offset,
        }.items()
        if v is not None
    }
    return await _run("search_restaurants", args)


@mcp.tool()
async def get_menu(
    restaurant_id: str,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    max_price: float | None = None,
    max_spice_level: int | None = None,
    min_rating: float | None = None,
    limit: int = 50,
    offset: int = 0,
) -> str:
    """Get a restaurant's menu filtered by the authenticated user's diet and allergens."""
    args = {
        k: v
        for k, v in {
            "restaurant_id": restaurant_id,
            "veg_type": veg_type,
            "jain_friendly": jain_friendly,
            "max_price": max_price,
            "max_spice_level": max_spice_level,
            "min_rating": min_rating,
            "limit": limit,
            "offset": offset,
        }.items()
        if v is not None
    }
    return await _run("get_menu", args)


@mcp.tool()
async def add_to_cart(dish_id: str, quantity: int = 1) -> str:
    """Add a dish to the authenticated user's active cart."""
    return await _run("add_to_cart", {"dish_id": dish_id, "quantity": quantity})


@mcp.tool()
async def view_cart() -> str:
    """View the authenticated user's active cart."""
    return await _run("view_cart", {})


@mcp.tool()
async def preview_order(delivery_address: str | None = None) -> str:
    """Validate the cart and return a preview with a confirmation_id required by place_order."""
    args = {"delivery_address": delivery_address} if delivery_address else {}
    return await _run("preview_order", args)


@mcp.tool()
async def place_order(
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> str:
    """Place an order using a valid, unexpired confirmation_id from preview_order."""
    return await _run(
        "place_order",
        {
            "confirmation_id": confirmation_id,
            "high_value_confirmed": high_value_confirmed,
        },
    )


@mcp.tool()
async def track_order(order_id: str) -> str:
    """Track an order's current simulated delivery status."""
    return await _run("track_order", {"order_id": order_id})


@mcp.tool()
async def cancel_order(order_id: str) -> str:
    """Request cancellation of an order if it has not yet started preparation."""
    return await _run("cancel_order", {"order_id": order_id})


def create_mcp_app():
    app = mcp.streamable_http_app()
    app.add_middleware(MCPBearerAuthMiddleware)
    return app