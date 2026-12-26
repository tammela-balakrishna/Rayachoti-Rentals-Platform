"""FastAPI application entrypoint, CORS middleware, lifespan, and router wiring."""

from contextlib import asynccontextmanager
import asyncio
import logging
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.utils.request_guard import RequestGuard
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, verify_db_connection
from app.services.operations import check_release_schema
from app.routers import rental_operations, external_listings
from app.routers import admin, auth, media, payments, properties, legal, rental_requirements, saved_properties, property_visits, notifications, discovery, assistant, market, intelligence, automation
from app.services.s3_service import LOCAL_UPLOAD_ROOT

logger = logging.getLogger("rayachoti_rentals")
if settings.ENVIRONMENT == "production":
    logger.setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Manage application startup checks and clean database pool disposal."""
    try:
        await verify_db_connection()
        logger.info("Database connectivity verified successfully.")
    except Exception as exc:
        logger.warning(
            "Database unavailable during startup (%s). API started; /health will report status.",
            type(exc).__name__,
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

app.add_middleware(RequestGuard, production=settings.ENVIRONMENT == "production", allow_local_upload=settings.ENVIRONMENT == "development", api_prefix=settings.API_V1_PREFIX)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Razorpay-Signature"],
    expose_headers=["X-Request-ID", "Retry-After"],
)


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    # Pydantic validation errors may include raw passwords, OTPs or arbitrary input.
    return JSONResponse(status_code=422, content={"detail": "Invalid request. Check the submitted fields."})


@app.middleware("http")
async def request_metrics(request: Request, call_next):
    started = perf_counter()
    code = 500
    try:
        response = await call_next(request)
        code = response.status_code
        if "authorization" in request.headers or request.url.path.startswith(settings.API_V1_PREFIX + "/auth/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response
    finally:
        # Log only route templates; never paths, query strings, auth headers or bodies.
        route = getattr(request.scope.get("route"), "path", "unmatched")
        logger.info("http route=%s method=%s status=%d duration_ms=%.1f",
                    route, request.method if request.method in {"GET","POST","PUT","PATCH","DELETE","OPTIONS","HEAD"} else "OTHER",
                    code, (perf_counter()-started)*1000)


@app.get("/health", tags=["System"], summary="Verify API and database connectivity")
async def health_check() -> dict[str, str]:
    started = perf_counter()
    try:
        async with asyncio.timeout(5):
            if not await verify_db_connection():
                raise RuntimeError("Database check failed")
        logger.info("database_health=healthy duration_ms=%.1f", (perf_counter()-started)*1000)
    except Exception as exc:
        logger.warning("database_health=failed duration_ms=%.1f", (perf_counter()-started)*1000)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
    }


app.include_router(rental_operations.router, prefix=settings.API_V1_PREFIX)
app.include_router(external_listings.router, prefix=settings.API_V1_PREFIX)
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


@app.get("/ready", tags=["System"], summary="Verify release database schema readiness")
async def readiness():
    try:
        if not await check_release_schema():
            raise RuntimeError("Schema mismatch")
    except Exception as exc:
        raise HTTPException(503, "Release not ready") from exc
    return {"status": "ok"}

