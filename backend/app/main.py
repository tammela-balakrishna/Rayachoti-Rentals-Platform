"""FastAPI application entrypoint, CORS middleware, lifespan, and router wiring."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, verify_db_connection
from app.routers import admin, auth, media, payments, properties, legal, rental_requirements, saved_properties, property_visits, notifications, discovery, assistant, market, intelligence, automation
from app.services.s3_service import LOCAL_UPLOAD_ROOT

logger = logging.getLogger("rayachoti_rentals")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Manage application startup checks and clean database pool disposal."""
    try:
        await verify_db_connection()
        logger.info("Database connectivity verified successfully.")
    except Exception as exc:
        logger.warning(
            "Database unavailable during startup (%s). API started; /health will report status.",
            exc,
        )
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Hyper-local residential & commercial house rental API for Rayachoti, "
        "Annamayya District, Andhra Pradesh — operated by Bala Tech IT Solution."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Razorpay-Signature"],
)


@app.get("/health", tags=["System"], summary="Verify API and database connectivity")
async def health_check() -> dict[str, str]:
    try:
        await verify_db_connection()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
    }


app.include_router(legal.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(properties.router, prefix=settings.API_V1_PREFIX)
app.include_router(rental_requirements.router, prefix=settings.API_V1_PREFIX)
app.include_router(saved_properties.router, prefix=settings.API_V1_PREFIX)
app.include_router(property_visits.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(discovery.router, prefix=settings.API_V1_PREFIX)
app.include_router(assistant.router, prefix=settings.API_V1_PREFIX)
app.include_router(market.router, prefix=settings.API_V1_PREFIX)
app.include_router(intelligence.router, prefix=settings.API_V1_PREFIX)
app.include_router(automation.router, prefix=settings.API_V1_PREFIX)
app.include_router(payments.router, prefix=settings.API_V1_PREFIX)
app.include_router(media.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)

if settings.ENVIRONMENT == "development":
    LOCAL_UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(LOCAL_UPLOAD_ROOT)), name="uploads")


@app.get("/live", tags=["System"])
async def liveness():
    return {"status": "ok"}
