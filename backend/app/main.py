
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.routes.health import router as health_router
from app.api.routes.restaurants import router as restaurants_router
from app.api.routes.dishes import router as dishes_router
from app.api.routes.auth import router as auth_router
from app.api.routes.users import router as users_router
from app.api.routes.cart import router as cart_router
from app.api.routes.orders import router as orders_router


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        description="Backend API for Twiggy Genie food ordering.",
        version="0.2.0",
        debug=settings.debug,
    )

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

    return application


app = create_app()
