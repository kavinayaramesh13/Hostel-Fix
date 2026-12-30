import os
from datetime import timedelta
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()


def _build_database_url() -> str:
    """Build the PostgreSQL SQLAlchemy URI from environment variables."""
    direct_url = os.getenv("DATABASE_URL", "").strip()
    if direct_url:
        # Normalize legacy postgres:// scheme if supplied.
        if direct_url.startswith("postgres://"):
            direct_url = "postgresql://" + direct_url[len("postgres://") :]
        return direct_url

    db_user = os.getenv("DB_USER", "postgres").strip()
    db_password = quote_plus(os.getenv("DB_PASSWORD", ""))
    db_host = os.getenv("DB_HOST", "localhost").strip()
    db_port = os.getenv("DB_PORT", "5432").strip()
    db_name = os.getenv("DB_NAME", "hostelfix_db").strip()

    auth = f"{db_user}:{db_password}" if db_password else db_user
    return f"postgresql://{auth}@{db_host}:{db_port}/{db_name}"


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()
    SQLALCHEMY_DATABASE_URI = _build_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "False").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"
