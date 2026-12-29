"""Private storage: S3 in production; local authenticated files during development."""
import io
import logging
import uuid
from django.conf import settings
from django.http import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import ValidationError
from .cloud_storage import active_connection, upload, download_url
import boto3

MAX_BYTES = 8 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 28_000_000


def sanitize(upload):
    if upload.size > MAX_BYTES:
        raise ValidationError({"photo": "Photo must be under 8 MB."})
    if upload.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValidationError({"photo": "Use JPEG, PNG or WebP photos."})
    try:
        img = Image.open(upload)
        if img.format not in {"JPEG", "PNG", "WEBP"} or img.width * img.height > 28_000_000:
            raise ValueError()
        img.load()
        img = ImageOps.exif_transpose(img).convert("RGB")
        # Keep enough pixels for small scale digits while bounding upload size.
        # The original reaches OCR on the device before this server-side copy is made.
        img.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
        data = io.BytesIO()
        quality = 92 if max(img.size) <= 1600 else 88
        img.save(data, format="JPEG", quality=quality, optimize=True)  # EXIF and metadata omitted
        return data.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError) as e:
        raise ValidationError({"photo": "Invalid or unsupported photo."}) from e


def s3_client():
    return boto3.client("s3", region_name=settings.AWS_REGION)


def save_photo(upload, shop_id, kind, asset_id=None):
    data = sanitize(upload)
    connection = active_connection(shop_id)
    if connection:
        section = {"items":"products","invoices":"invoices"}.get(kind,"wastage")
        public_id = f"wastage-tracker/{shop_id}/{section}/{asset_id or uuid.uuid4().hex}"
        return upload_cloud_photo(connection, data, public_id), connection
    key = f"shops/{shop_id}/{kind}/{uuid.uuid4().hex}.jpg"
    if settings.PHOTO_BUCKET and settings.DEBUG:
        s3_client().put_object(Bucket=settings.PHOTO_BUCKET, Key=key, Body=data,
                              ContentType="image/jpeg", ServerSideEncryption="AES256")
    elif settings.DEBUG:
        path = settings.PRIVATE_PHOTO_ROOT / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    else:
        raise ValidationError({"photo": "Connect this shop's Cloudinary account before uploading photos."})
    return key, None


def upload_cloud_photo(connection, data, public_id):
    upload(connection, data, public_id)
    return public_id


def delete_photo(key):
    if not key:
        return
    try:
        if settings.PHOTO_BUCKET:
            s3_client().delete_object(Bucket=settings.PHOTO_BUCKET, Key=key)
        elif settings.DEBUG:
            (settings.PRIVATE_PHOTO_ROOT / key).unlink(missing_ok=True)
    except Exception:
        # Never misreport a successfully committed database deletion as failed.
        logging.getLogger("tracking.audit").exception("Private photo cleanup failed; operator reconciliation required.")


def photo_url(key, request, kind, pk, connection=None):
    if not key:
        return None
    if connection:
        if connection.shop_id != request.user.shop_id:
            return None
        return download_url(connection, key)
    if settings.PHOTO_BUCKET:
        return s3_client().generate_presigned_url("get_object", Params={"Bucket": settings.PHOTO_BUCKET, "Key": key}, ExpiresIn=300)
    if settings.DEBUG:
        return request.build_absolute_uri(f"/api/photos/{kind}/{pk}/")
    return None


def local_photo(key):
    if not settings.DEBUG or settings.PHOTO_BUCKET or not key:
        from rest_framework.exceptions import NotFound
        raise NotFound()
    path = settings.PRIVATE_PHOTO_ROOT / key
    if not path.is_file():
        from rest_framework.exceptions import NotFound
        raise NotFound()
    response = FileResponse(path.open("rb"), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    return response
