"""Environment-driven settings. No production secrets or local credentials in code."""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]
CORS_ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "accounts",
    "tracking",
    "retail",
]
MIDDLEWARE = [
    *(["common.cors.LocalDevCorsMiddleware"] if (DEBUG or CORS_ALLOWED_ORIGINS) else []),
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

USE_MYSQL = os.getenv("DB_ENGINE", "").strip().lower() == "mysql"
USE_LOCAL_SQLITE = (not USE_MYSQL) and DEBUG and os.getenv("DJANGO_LOCAL_SQLITE") == "1"
if USE_LOCAL_SQLITE:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
elif USE_MYSQL:
    import pymysql
    pymysql.install_as_MySQLdb()
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "veg"),
            "USER": os.getenv("DB_USER", "root"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES', default_storage_engine=INNODB",
            },
            "TEST": {
                "CHARSET": "utf8mb4",
                "COLLATION": "utf8mb4_unicode_ci",
            },
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "wastage"),
            "USER": os.getenv("POSTGRES_USER", "wastage"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
            "OPTIONS": {"sslmode": os.getenv("POSTGRES_SSLMODE", "prefer" if DEBUG else "require")},
        }
    }
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True
LANGUAGE_CODE = "en-us"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Production requires a shared Redis cache for atomic lockout counters. DRF
# throttles remain best-effort: enforce additional limits at the reverse proxy.
CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "auth-local"}
        if DEBUG
        else {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": os.environ["REDIS_URL"].strip().strip('"').strip("'"),
            "OPTIONS": {
                "socket_connect_timeout": 5,
                "socket_timeout": 5,
            },
        }
    )
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("rest_framework_simplejwt.authentication.JWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "EXCEPTION_HANDLER": "common.errors.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {"login_ip": "20/min", "token_refresh": "30/min", "signup_ip": "5/min", "recovery_ip": "5/min", "account_action": "5/min"},
    # The default, direct server trusts REMOTE_ADDR. Configure only trusted proxy
    # hops at deployment, after ensuring the proxy strips inbound forwarded headers.
    "NUM_PROXIES": int(os.getenv("DRF_NUM_PROXIES", "0")),
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "CHECK_REVOKE_TOKEN": True,
}
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
X_FRAME_OPTIONS = "DENY"
if os.getenv("TRUST_HTTPS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

PHOTO_BUCKET = os.getenv("AWS_PHOTO_BUCKET", "")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
PRIVATE_PHOTO_ROOT = BASE_DIR / ".private-photos"
CLOUDINARY_ENCRYPTION_KEY = os.getenv("CLOUDINARY_ENCRYPTION_KEY", "")
DATA_UPLOAD_MAX_MEMORY_SIZE = 9 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
ENFORCE_SUBSCRIPTION = os.getenv("ENFORCE_SUBSCRIPTION", "0" if DEBUG else "1") == "1"
# Only the backend reads this optional, git-ignored local configuration.
from .payment_env import read_payment_env, payment_value
_payment_private = (
    {} if os.environ.get("DJANGO_SETTINGS_MODULE") == "config.settings_test"
    else read_payment_env(BASE_DIR / "razorpay-keys.env")
)

def _payment_setting(key, default=""):
    return payment_value(key, os.environ, _payment_private, default)

RAZORPAY_KEY_ID = _payment_setting("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = _payment_setting("RAZORPAY_KEY_SECRET", "")
RAZORPAY_PLAN_ID = _payment_setting("RAZORPAY_PLAN_ID", "")
RAZORPAY_TOTAL_COUNT = int(_payment_setting("RAZORPAY_TOTAL_COUNT", "12"))
RAZORPAY_WEBHOOK_SECRET = _payment_setting("RAZORPAY_WEBHOOK_SECRET", "")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "loggers": {
        "tracking.audit": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "common.errors": {"handlers": ["console"], "level": "ERROR", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}
if os.getenv("AUDIT_LOG_FILE"):
    LOGGING["handlers"]["audit_file"] = {"class": "logging.handlers.RotatingFileHandler",
        "filename": os.environ["AUDIT_LOG_FILE"], "maxBytes": 10 * 1024 * 1024,
        "backupCount": 14, "encoding": "utf-8"}
    LOGGING["loggers"]["tracking.audit"]["handlers"].append("audit_file")
if os.getenv("SENTRY_DSN"):
    import sentry_sdk
    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], send_default_pii=False, traces_sample_rate=0.0)

# Self-service signup: production requires explicit enablement and SMTP verification by default.
PUBLIC_SIGNUP_ENABLED = os.getenv("PUBLIC_SIGNUP_ENABLED", "1" if DEBUG else "0") == "1"
SIGNUP_REQUIRE_EMAIL = os.getenv("SIGNUP_REQUIRE_EMAIL", "0" if DEBUG else "1") == "1"
PUBLIC_WEB_URL = os.getenv("PUBLIC_WEB_URL", "http://localhost:8000" if DEBUG else "").rstrip("/")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "noreply@wastagetracker.local" if DEBUG else "")
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend" if (DEBUG and not EMAIL_HOST) else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
RAZORPAY_MONTHLY_PLAN_ID = _payment_setting("RAZORPAY_MONTHLY_PLAN_ID", "")
RAZORPAY_YEARLY_PLAN_ID = _payment_setting("RAZORPAY_YEARLY_PLAN_ID", "")
RAZORPAY_YEARLY_TOTAL_COUNT = int(_payment_setting("RAZORPAY_YEARLY_TOTAL_COUNT", "3"))

LEGAL_VERSION = os.getenv("LEGAL_VERSION", "development-draft-v1" if DEBUG else "")
LEGAL_TERMS_URL = os.getenv("LEGAL_TERMS_URL", "")
LEGAL_PRIVACY_URL = os.getenv("LEGAL_PRIVACY_URL", "")
EMAIL_TIMEOUT = 15
PASSWORD_RESET_TIMEOUT = 3600
