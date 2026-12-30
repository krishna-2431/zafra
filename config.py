import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def normalize_database_url(raw_url: str | None) -> str:
    if not raw_url or not raw_url.strip():
        return f"sqlite:///{(BASE_DIR / 'zafra.db').as_posix()}"

    url = raw_url.strip()
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        relative = url[len("sqlite:///"):]
        if relative and relative != ":memory:" and not Path(relative).is_absolute():
            return f"sqlite:///{(BASE_DIR / relative).as_posix()}"
    return url


class BaseConfig:
    BRAND_NAME = "Zafra"
    BRAND_TAGLINE = "Good kitchens, right to your door."
    DEFAULT_CITY = "Bengaluru"
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-zafra-change-in-production")
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.getenv("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=7)

    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None
    WTF_CSRF_HEADERS = ["X-CSRFToken", "X-CSRF-Token"]

    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = os.getenv("RATELIMIT_ENABLED", "true").lower() == "true"

    # Pricing rule: menu prices are tax-exclusive. 5% GST (500 basis points) on food subtotal after discount.
    TAX_RATE_BPS = int(os.getenv("TAX_RATE_BPS", "500"))
    MAX_ITEM_QUANTITY = 20
    DEFAULT_PAGE_SIZE = 12
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024
    ADMIN_PATH = os.getenv("ADMIN_PATH", "").strip().strip("/")
    OLA_MAPS_API_KEY = os.getenv("OLA_MAPS_API_KEY", "").strip()


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-zafra"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED = True
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    ADMIN_PATH = "secret-admin-test-path"


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config():
    env = os.getenv("FLASK_ENV", "development").strip().lower()
    return CONFIG_MAP.get(env, DevelopmentConfig)
