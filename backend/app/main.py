
import asyncio
import logging
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.services.order_simulator import run_order_simulator

from app.api.routes.health import router as health_router
from app.api.routes.restaurants import router as restaurants_router
from app.api.routes.dishes import router as dishes_router
from app.api.routes.auth import router as auth_router
from app.api.routes.users import router as users_router
from app.api.routes.cart import router as cart_router
from app.api.routes.orders import router as orders_router
from app.api.routes.chat import router as chat_router
from app.api.routes.eval import router as eval_router
from app.mcp_server import create_mcp_app, mcp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    force=True,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    simulator_task = None

    if settings.order_simulator_enabled:
        simulator_task = asyncio.create_task(run_order_simulator())

    try:
        # Mounted apps don't run their own lifespan, so start MCP here.
        async with mcp.session_manager.run():
            yield
    finally:
        if simulator_task is not None:
            simulator_task.cancel()

            try:
                await simulator_task
            except asyncio.CancelledError:
                logger.info("Order simulator stopped.")


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        description="Backend API for Twiggy Genie food ordering.",
        version="0.3.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    logger.info("CORS_ORIGINS raw=%r parsed=%r", settings.cors_origins, settings.cors_origin_list)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(restaurants_router)
    application.include_router(dishes_router)
    application.include_router(auth_router)
    application.include_router(users_router)
    application.include_router(cart_router)
    application.include_router(orders_router)
    application.include_router(chat_router)
    application.include_router(eval_router)
    application.mount("/mcp", create_mcp_app())
    return application


app = create_app()
