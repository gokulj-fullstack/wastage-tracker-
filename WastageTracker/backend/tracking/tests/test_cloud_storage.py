from unittest.mock import patch
from io import BytesIO
from tempfile import TemporaryDirectory
from pathlib import Path
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image

from cryptography.fernet import Fernet
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Shop, User
from tracking.cloud_storage import decrypt, download_url
from tracking.cloud_storage import CloudStorageUnavailable
from tracking.models import CloudStorageConnection, Item


class CloudStorageSecurityTests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name="First")
        self.other_shop = Shop.objects.create(name="Second")
        self.owner = User.objects.create_user("first@example.test", "test-password-123!", shop=self.shop, name="First", role="owner")
        self.staff = User.objects.create_user("staff@example.test", "test-password-123!", shop=self.shop, name="Staff", role="staff")
        self.other = User.objects.create_user("other@example.test", "test-password-123!", shop=self.other_shop, name="Other", role="owner")
        self.key = Fernet.generate_key().decode()
        self.override = override_settings(CLOUDINARY_ENCRYPTION_KEY=self.key, DEBUG=True)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.login(self.owner)

    def login(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")

    @patch("tracking.cloud_views.verify")
    def test_owner_only_encrypted_and_no_secret_in_response(self, verify):
        data = {"cloud_name": "first-cloud", "api_key": "dedicated-key", "api_secret": "private-secret"}
        response = self.client.patch("/api/cloud-storage/", data, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("private-secret", str(response.data))
        connection = CloudStorageConnection.objects.get(shop=self.shop)
        self.assertNotIn("private-secret", connection.api_secret_encrypted)
        self.assertEqual(decrypt(connection.api_secret_encrypted), "private-secret")
        self.login(self.staff)
        self.assertEqual(self.client.get("/api/cloud-storage/").status_code, 403)
        self.assertEqual(self.client.patch("/api/cloud-storage/", data, format="json").status_code, 403)
        self.login(self.other)
        self.assertFalse(self.client.get("/api/cloud-storage/").data["connected"])

    @patch("tracking.cloud_views.verify")
    def test_rotation_disconnect_and_historical_photo(self, verify):
        self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key-a", "api_secret": "secret-a"}, format="json")
        old = CloudStorageConnection.objects.get(shop=self.shop)
        item = Item.objects.create(shop=self.shop, name_en="Apple", category="fruit", photo="wastage-tracker/1/products/a", photo_connection=old)
        self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key-b", "api_secret": "secret-b"}, format="json")
        self.assertEqual(CloudStorageConnection.objects.filter(shop=self.shop).count(), 1)
        self.client.patch("/api/cloud-storage/", {"cloud_name": "second", "api_key": "key-c", "api_secret": "secret-c"}, format="json")
        old.refresh_from_db()
        self.assertFalse(old.active)
        self.assertEqual(item.photo_connection_id, old.pk)
        self.client.delete("/api/cloud-storage/")
        self.assertEqual(CloudStorageConnection.objects.filter(shop=self.shop, active=True).count(), 0)
        self.assertEqual(CloudStorageConnection.objects.filter(shop=self.shop).count(), 2)

    @patch("tracking.cloud_views.verify")
    def test_credential_rejection_and_https(self, verify):
        verify.side_effect = ValidationError({"credentials": "Rejected."})
        rejected = self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key", "api_secret": "secret"}, format="json")
        self.assertEqual(rejected.status_code, 400)
        self.assertFalse(CloudStorageConnection.objects.exists())
        with override_settings(DEBUG=False):
            response = self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key", "api_secret": "secret"}, format="json")
            self.assertEqual(response.status_code, 400)

    @patch("tracking.cloud_views.verify")
    def test_signed_url_uses_historical_connection(self, verify):
        self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key", "api_secret": "secret"}, format="json")
        connection = CloudStorageConnection.objects.get(shop=self.shop)
        url = download_url(connection, "wastage-tracker/1/products/a")
        self.assertIn("expires_at=", url)
        self.assertIn("signature=", url)
        self.assertNotIn("secret", url)

    @patch("tracking.cloud_views.verify")
    @patch("tracking.cloud_storage.requests.post")
    def test_shop_upload_is_authenticated_and_cross_shop_hidden(self, post, verify):
        self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key", "api_secret": "secret"}, format="json")
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"public_id": "", "type": "authenticated"}
        def response(*args, **kwargs):
            post.return_value.json.return_value["public_id"] = kwargs["data"]["public_id"]
            return post.return_value
        post.side_effect = response
        photo = BytesIO()
        Image.new("RGB", (20, 20), "green").save(photo, format="JPEG")
        result = self.client.post("/api/items/", {"name_en": "Banana", "category": "fruit", "unit": "kg", "cost_price": "10", "image": SimpleUploadedFile("photo.jpg", photo.getvalue(), content_type="image/jpeg")}, format="multipart")
        self.assertEqual(result.status_code, 201, result.data)
        item = Item.objects.get(pk=result.data["id"])
        self.assertTrue(item.photo.startswith(f"wastage-tracker/{self.shop.pk}/products/"))
        self.assertEqual(item.photo_connection.shop_id, self.shop.pk)
        self.assertEqual(post.call_args.kwargs["data"]["type"], "authenticated")
        self.login(self.other)
        self.assertEqual(self.client.get(f"/api/items/{item.pk}/").status_code, 404)

    @patch("tracking.cloud_views.verify")
    @patch("tracking.management.commands.migrate_legacy_photos.upload")
    def test_legacy_migration_preserves_source(self, upload, verify):
        self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key", "api_secret": "secret"}, format="json")
        with TemporaryDirectory() as temp, override_settings(PRIVATE_PHOTO_ROOT=Path(temp), PHOTO_BUCKET="", DEBUG=True):
            old = Path(temp) / "shops" / str(self.shop.pk) / "items" / "old.jpg"
            old.parent.mkdir(parents=True)
            old.write_bytes(b"legacy")
            item = Item.objects.create(shop=self.shop, name_en="Orange", category="fruit", photo=f"shops/{self.shop.pk}/items/old.jpg")
            call_command("migrate_legacy_photos", shop_id=self.shop.pk, execute=True)
            item.refresh_from_db()
            self.assertEqual(item.photo_connection.shop_id, self.shop.pk)
            self.assertTrue(old.exists())
            upload.assert_called_once()

    @patch("tracking.cloud_views.verify")
    @patch("tracking.cloud_storage.requests.post")
    def test_failed_upload_keeps_entry_retryable_with_same_asset_id(self, post, verify):
        from tracking.models import WastageType, Wastage
        item = Item.objects.create(shop=self.shop, name_en="Tomato", category="vegetable", cost_price="40")
        kind = WastageType.objects.first()
        self.client.patch("/api/cloud-storage/", {"cloud_name": "first", "api_key": "key", "api_secret": "secret"}, format="json")
        from uuid import uuid4
        entry_id = str(uuid4())
        photo = BytesIO()
        Image.new("RGB", (20, 20), "green").save(photo, format="JPEG")
        def payload():
            return {"id": entry_id, "item_id": item.pk, "wastage_type_id": kind.pk,
                    "weight_kg": "1.000", "weight_source": "manual",
                    "photo": SimpleUploadedFile("proof.jpg", photo.getvalue(), content_type="image/jpeg")}
        post.side_effect = CloudStorageUnavailable()
        failed = self.client.post("/api/wastage/", payload(), format="multipart")
        self.assertEqual(failed.status_code, 503)
        self.assertFalse(Wastage.objects.filter(pk=entry_id).exists())
        def succeeds(*args, **kwargs):
            response = type("Response", (), {"status_code": 200, "json": lambda self: {"public_id": kwargs["data"]["public_id"], "type": "authenticated"}})()
            return response
        post.side_effect = succeeds
        saved = self.client.post("/api/wastage/", payload(), format="multipart")
        self.assertEqual(saved.status_code, 201, saved.data)
        self.assertEqual(self.client.post("/api/wastage/", payload(), format="multipart").status_code, 200)
        self.assertEqual(Wastage.objects.filter(pk=entry_id).count(), 1)
        self.assertEqual(post.call_args.kwargs["data"]["public_id"], f"wastage-tracker/{self.shop.pk}/wastage/{entry_id}")
