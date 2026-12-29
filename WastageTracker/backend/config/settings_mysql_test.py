"""Isolated MySQL test settings (creates/destroys test_veg; never modifies live veg)."""
import os
from secrets import token_urlsafe

os.environ.setdefault("DJANGO_SECRET_KEY", token_urlsafe(48))
os.environ["DJANGO_DEBUG"] = "1"
from .settings import *  # noqa: F403,E402

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SECURE_SSL_REDIRECT = False
ENFORCE_SUBSCRIPTION = False
PHOTO_BUCKET = ""
DEBUG = True
