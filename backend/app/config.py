"""Configuration for each application environment."""

import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    """Read a boolean environment variable."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    """Settings shared by every environment."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///helpdesk.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "jwt-secret-string")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
    # Hosts that sync their clock can step backwards while tokens are in
    # flight; tolerate a few seconds of skew instead of rejecting a freshly
    # issued token whose iat briefly sits in the future.
    JWT_DECODE_LEEWAY = int(os.environ.get("JWT_DECODE_LEEWAY", "10"))

    # Access tokens travel in headers; refresh tokens live in HttpOnly cookies
    # scoped to the auth blueprint.
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_COOKIE_SECURE = _env_bool("JWT_COOKIE_SECURE", False)
    JWT_COOKIE_SAMESITE = os.environ.get("JWT_COOKIE_SAMESITE", "Strict")
    JWT_COOKIE_DOMAIN = os.environ.get("JWT_COOKIE_DOMAIN") or None
    JWT_REFRESH_COOKIE_PATH = "/api/auth"
    # The CSRF double-submit cookie must stay readable from the SPA, which
    # lives outside /api/auth.
    JWT_REFRESH_CSRF_COOKIE_PATH = "/"

    # Auth endpoints are limited per client IP. The default memory backend is
    # per process: production with several workers needs a shared backend
    # such as RATELIMIT_STORAGE_URI=redis://host:6379.
    RATELIMIT_ENABLED = _env_bool("RATELIMIT_ENABLED", True)
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
    LOG_JSON = _env_bool("LOG_JSON", False)
    CORS_ORIGINS = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    TESTING = False
    DEBUG = False
    CREATE_TABLES = False


class DevelopmentConfig(BaseConfig):
    """Settings for local development."""

    DEBUG = True
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "DEBUG").upper()


class TestingConfig(BaseConfig):
    """Isolated settings for the test suite."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_SECRET_KEY = "test-jwt-secret-32chars-long-key"
    CREATE_TABLES = True
    LOG_LEVEL = "WARNING"
    CORS_ORIGINS = "*"
    RATELIMIT_ENABLED = False


class ProductionConfig(BaseConfig):
    """Settings for production."""

    CREATE_TABLES = False
    JWT_COOKIE_SECURE = _env_bool("JWT_COOKIE_SECURE", True)
    LOG_JSON = _env_bool("LOG_JSON", True)
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()


CONFIGS: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "dev": DevelopmentConfig,
    "testing": TestingConfig,
    "test": TestingConfig,
    "production": ProductionConfig,
    "prod": ProductionConfig,
}


def get_config(env: str | None = None) -> type[BaseConfig]:
    """Return the configuration class for the given environment.

    Args:
        env: Environment name. Falls back to ``FLASK_ENV`` or ``APP_ENV``
            and finally to ``development``.
    """
    name = (
        env
        or os.environ.get("FLASK_ENV")
        or os.environ.get("APP_ENV")
        or "development"
    ).lower()
    return CONFIGS.get(name, DevelopmentConfig)
