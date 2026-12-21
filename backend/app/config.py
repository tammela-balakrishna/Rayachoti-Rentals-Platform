"""Centralized application settings backed by environment variables."""

from functools import lru_cache
import json
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration for FastAPI, RDS, S3, JWT, and Razorpay."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "Rayachoti Rentals API — Bala Tech IT Solution"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # CORS origins: accepts JSON list or comma-separated URLs
    CORS_ORIGINS: str | list[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # PostgreSQL / Amazon RDS
    DATABASE_URL: str = (
        "postgresql+asyncpg://rayachoti_admin:rayachoti_dev_pass@localhost:5432/rayachoti_rentals"
    )
    DB_SSL_REQUIRE: bool = False
    DB_CONNECT_TIMEOUT: int = Field(8, ge=1, le=20)
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False

    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    # Temporary opt-in for older clients; never grants admin access.
    ALLOW_LEGACY_AUTH: bool = False

    # JWT Authentication
    JWT_SECRET_KEY: str = "dev-only-change-this-to-a-64-char-random-secret-key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # AWS S3 & CloudFront (ap-south-1 Mumbai)
    AWS_REGION: str = "ap-south-1"
    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: str | None = None
    S3_BUCKET_NAME: str = "rayachoti-rentals-media"
    CLOUDFRONT_DOMAIN: str | None = None
    PRESIGNED_URL_EXPIRY_SECONDS: int = 300

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    CLOUDINARY_FOLDER: str = "rayachoti-rentals"

    @model_validator(mode="after")
    def validate_production(self):
        if self.ENVIRONMENT == "production":
            if len(self.JWT_SECRET_KEY) < 32 or self.JWT_SECRET_KEY.startswith("dev-only"):
                raise ValueError("Production requires a strong JWT secret")
            if not self.DB_SSL_REQUIRE or not self.DATABASE_URL.startswith("postgresql+asyncpg://"):
                raise ValueError("Production requires PostgreSQL with SSL")
            if self.ALLOW_MOCK_PAYMENTS or self.DEBUG or self.DB_ECHO:
                raise ValueError("Mock payments and debug logging are prohibited in production")
        return self

    # Optional provider integrations. Disabled by default; credentials remain server-only.
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEOAPIFY_API_KEY: str = ""
    FCM_ENABLED: bool = False
    FCM_DEDICATED_SCHEDULE: bool = False
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""
    GOOGLE_APPLICATION_CREDENTIALS: str = ""
    FCM_SITE_URL: str = "https://rcthomerentals.balatech.tech"

    # Razorpay Payments
    RAZORPAY_KEY_ID: str | None = None
    RAZORPAY_KEY_SECRET: str | None = None
    RAZORPAY_WEBHOOK_SECRET: str | None = None
    ALLOW_MOCK_PAYMENTS: bool = False

    # Server-authoritative owner plan pricing (INR in paise) & quotas
    FREE_PLAN_MAX_ACTIVE_LISTINGS: int = 1
    FREE_PLAN_DURATION_DAYS: int = 30
    AVAILABILITY_CONFIRMATION_DAYS: int = Field(14, ge=1, le=60)
    AVAILABILITY_REMINDER_DAYS: int = Field(2, ge=0, le=14)
    BOOST_PLAN_PRICE_PAISE: int = 29900
    BOOST_PLAN_DURATION_DAYS: int = 30
    ASSISTED_PLAN_PRICE_PAISE: int = 99900
    ASSISTED_PLAN_DURATION_DAYS: int = 45

    @property
    def allowed_origins(self) -> list[str]:
        """Normalize CORS origins into a clean list of origin strings."""
        if isinstance(self.CORS_ORIGINS, list):
            return [origin.strip() for origin in self.CORS_ORIGINS if origin.strip()]
        raw = self.CORS_ORIGINS.strip()
        if raw.startswith("["):
            parsed = json.loads(raw)
            return [str(origin).strip() for origin in parsed if str(origin).strip()]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def s3_public_base_url(self) -> str:
        """Resolve CDN base URL or regional S3 bucket URL."""
        if self.CLOUDFRONT_DOMAIN:
            domain = self.CLOUDFRONT_DOMAIN.rstrip("/")
            return domain if domain.startswith("http") else f"https://{domain}"
        return f"https://{self.S3_BUCKET_NAME}.s3.{self.AWS_REGION}.amazonaws.com"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
