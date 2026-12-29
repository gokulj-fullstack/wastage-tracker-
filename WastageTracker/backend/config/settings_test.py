"""Tests use an isolated in-memory database; never used for deployment."""
import os
from secrets import token_urlsafe

os.environ.setdefault("DJANGO_SECRET_KEY", token_urlsafe(48))
os.environ["DJANGO_DEBUG"] = "1"
from .settings import *  # noqa: F403,E402

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SECURE_SSL_REDIRECT = False

ENFORCE_SUBSCRIPTION = False
PHOTO_BUCKET = ""
DEBUG = True
