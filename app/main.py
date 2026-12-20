import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.api.routers import auth, health, users
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import InMemoryRateLimiter, RateLimitMiddleware, RateLimitRule
from app.db.session import get_db
from app.services.user_service import UserService

settings = get_settings()
configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Bootstrap opcional de admin inicial (idempotente).
    db = next(get_db())
    try:
        created_or_existing = UserService(db).ensure_initial_superuser()
        if created_or_existing and settings.first_superuser_email:
            logger.info("Initial superuser ensured for %s", settings.first_superuser_email)
    except Exception:
        # No bloqueamos el arranque por un fallo de bootstrap (p. ej. migración pendiente en dev).
        logger.exception("Could not ensure initial superuser on startup")
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Starter kit de API lista para producción con FastAPI, PostgreSQL y Docker. "
            "Incluye autenticación JWT (access/refresh), RBAC, recuperación de contraseña, "
            "rate limiting y manejo de errores uniforme."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        swagger_ui_parameters={"persistAuthorization": True},
    )

    # Guardamos logger en app para el handler global.
    app.logger = logger  # type: ignore[attr-defined]

    register_exception_handlers(app)

    # CORS estricto desde entorno (sin wildcard por defecto).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_methods_list,
        allow_headers=settings.cors_headers_list,
    )

    # Rate limiting básico en memoria.
    app.add_middleware(
        RateLimitMiddleware,
        limiter=InMemoryRateLimiter(),
        default_rule=RateLimitRule.parse(settings.rate_limit_default),
        auth_rule=RateLimitRule.parse(settings.rate_limit_auth),
    )

    # Routers
    app.include_router(health.router)
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")

    def custom_openapi() -> dict:
        if app.openapi_schema:
            return app.openapi_schema
        openapi_schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        openapi_schema.setdefault("components", {}).setdefault("securitySchemes", {}).update(
            {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": "Pega aquí el access token JWT.",
                }
            }
        )
        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
