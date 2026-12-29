"""Per-shop Cloudinary operations. No process-wide Cloudinary configuration."""
import hashlib
import re
import time
from urllib.parse import urlencode

import requests
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError

from .models import CloudStorageConnection


class CloudStorageUnavailable(APIException):
    status_code = 503
    default_detail = "Cloud photo storage is unavailable. The upload will retry."


def cipher():
    if not settings.CLOUDINARY_ENCRYPTION_KEY:
        raise RuntimeError("CLOUDINARY_ENCRYPTION_KEY is required for Cloudinary storage")
    return Fernet(settings.CLOUDINARY_ENCRYPTION_KEY.encode())


def encrypt(value):
    return cipher().encrypt(value.encode()).decode()


def decrypt(value):
    try:
        return cipher().decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise CloudStorageUnavailable() from exc


def credentials(connection):
    return decrypt(connection.api_key_encrypted), decrypt(connection.api_secret_encrypted)


def verify(cloud_name, api_key, api_secret):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", cloud_name):
        raise ValidationError({"cloud_name": "Invalid cloud name."})
    try:
        response = requests.get(
            f"https://api.cloudinary.com/v1_1/{cloud_name}/ping",
            auth=(api_key, api_secret), timeout=8, allow_redirects=False,
        )
    except requests.RequestException:
        raise CloudStorageUnavailable() from None
    if response.status_code in (401, 403):
        raise ValidationError({"credentials": "Cloudinary rejected these credentials. Check the dedicated API key and secret."})
    try:
        healthy = response.status_code == 200 and response.json().get("status") == "ok"
    except ValueError:
        healthy = False
    if not healthy:
        raise CloudStorageUnavailable()


def active_connection(shop_id):
    return CloudStorageConnection.objects.filter(shop_id=shop_id, active=True).order_by("-id").first()


def upload(connection, data, public_id):
    api_key, api_secret = credentials(connection)
    # Basic authentication is only sent to Cloudinary over HTTPS. A stable public ID
    # makes retries safe after a successful upload but before a database commit.
    try:
        response = requests.post(
            f"https://api.cloudinary.com/v1_1/{connection.cloud_name}/image/upload",
            auth=(api_key, api_secret),
            data={"public_id": public_id, "type": "authenticated", "overwrite": "true", "unique_filename": "false"},
            files={"file": ("photo.jpg", data, "image/jpeg")}, timeout=25, allow_redirects=False,
        )
    except requests.RequestException:
        raise CloudStorageUnavailable() from None
    if response.status_code != 200:
        raise CloudStorageUnavailable()
    try:
        result = response.json()
    except ValueError as exc:
        raise CloudStorageUnavailable() from exc
    if result.get("public_id") != public_id or result.get("type") != "authenticated":
        raise CloudStorageUnavailable()
    return public_id


def download_url(connection, public_id):
    api_key, api_secret = credentials(connection)
    params = {"public_id": public_id, "format": "jpg", "type": "authenticated", "expires_at": int(time.time()) + 120, "timestamp": int(time.time())}
    signed = "&".join(f"{key}={params[key]}" for key in sorted(params)) + api_secret
    params["signature"] = hashlib.sha1(signed.encode()).hexdigest()
    params["api_key"] = api_key
    return f"https://api.cloudinary.com/v1_1/{connection.cloud_name}/image/download?{urlencode(params)}"
