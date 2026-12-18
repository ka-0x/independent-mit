"""Independent MIT — production settings.

Loaded only when DJANGO_SETTINGS_MODULE=config.settings_production.
Local development keeps using config.settings and is not affected.

This module fails closed: missing or weak secrets, missing host lists, and
requests to enable the lab runner without a verified sandbox stop Django at
start-up. Nothing is auto-generated here; every value comes from the
environment (or the ignored .env.production file on the server).
"""
import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F401,F403  (base settings, local behaviour)

_WEAK_SECRET_VALUES = {
    "dev-insecure-key-change-me-before-remote-access",
    "change-me-to-a-long-random-string",
    "replace-me",
}
_WEAK_DB_PASSWORDS = {
    "change-me-postgres-password",
    "imit_local_password",
    "replace-with-a-strong-password",
    "postgres",
    "password",
}


def _split(value):
    return [item.strip() for item in value.split(",") if item.strip()]


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Production setting {name} is required and must not be empty.")
    return value


# Never rely on the development fallback or the .env file's debug flag.
DEBUG = False
if os.environ.get("DJANGO_DEBUG", "").strip().lower() in ("1", "true", "yes"):
    raise ImproperlyConfigured("DJANGO_DEBUG must be false in production.")

SECRET_KEY = _required("DJANGO_SECRET_KEY")
if (
    len(SECRET_KEY) < 50
    or SECRET_KEY in _WEAK_SECRET_VALUES
    or "change-me" in SECRET_KEY.lower()
    or SECRET_KEY.lower() == "secret"
):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be a unique random value of at least 50 characters. "
        "Generate one with: python3 -c \"import secrets; print(secrets.token_urlsafe(50))\""
    )

ALLOWED_HOSTS = _split(_required("DJANGO_ALLOWED_HOSTS"))
if "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must list explicit host names, not '*'.")

# Database: PostgreSQL only, with a strong password. Compose builds DATABASE_URL
# from POSTGRES_PASSWORD; this check protects against a weak or placeholder value.
_database_url = os.environ.get("DATABASE_URL", "")
if not _database_url.startswith(("postgres://", "postgresql://")):
    raise ImproperlyConfigured("DATABASE_URL must be a PostgreSQL URL in production.")
_db_password = str(DATABASES["default"].get("PASSWORD") or "")
if (
    not _db_password
    or len(_db_password) < 16
    or _db_password in _WEAK_DB_PASSWORDS
    or "change-me" in _db_password.lower()
    or "replace-with" in _db_password.lower()
):
    raise ImproperlyConfigured(
        "The PostgreSQL password must be a strong value of at least 16 characters. "
        "Set POSTGRES_PASSWORD in .env.production (use letters and digits only, or URL-encode it)."
    )

# HTTPS only, behind the Caddy reverse proxy.
CSRF_TRUSTED_ORIGINS = _split(_required("CSRF_TRUSTED_ORIGINS"))
if not all(origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("CSRF_TRUSTED_ORIGINS must contain https:// origins only.")

CORS_ALLOWED_ORIGINS = _split(os.environ.get("CORS_ALLOWED_ORIGINS", ""))
if CORS_ALLOWED_ORIGINS and not all(origin.startswith("https://") for origin in CORS_ALLOWED_ORIGINS):
    raise ImproperlyConfigured("CORS_ALLOWED_ORIGINS must contain https:// origins only.")

# Correct client scheme when Caddy forwards HTTPS traffic to nginx/gunicorn.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

# Cookies and transport security.
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Laboratory code execution is OFF in production.
# The current runner either uses a host Docker socket or an unconfined
# subprocess; neither is an acceptable boundary for public untrusted code.
# The flag is explicit and fails closed until an isolated sandbox is verified.
IMIT_ENABLE_PUBLIC_LABS = os.environ.get("IMIT_ENABLE_PUBLIC_LABS", "false").strip().lower() in ("1", "true", "yes")
if IMIT_ENABLE_PUBLIC_LABS:
    raise ImproperlyConfigured(
        "IMIT_ENABLE_PUBLIC_LABS=true is refused: this release has no verified isolated production "
        "sandbox. See docs/PRODUCTION_SECURITY.md before enabling public lab execution."
    )
LAB_EXECUTION_ENABLED = False
LAB_USE_DOCKER = False

# Public self-registration is disabled in production. Accounts are created by
# an administrator in Django admin. The setting cannot be turned on by env.
ALLOW_PUBLIC_REGISTRATION = False
if os.environ.get("DJANGO_ALLOW_PUBLIC_REGISTRATION", "").strip().lower() in ("1", "true", "yes"):
    raise ImproperlyConfigured(
        "Public registration cannot be enabled in production. Create accounts in Django admin."
    )

# Logs go to stdout/stderr so Docker can collect them. No secrets are logged.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
    },
    "root": {"handlers": ["console"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.db.backends": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
