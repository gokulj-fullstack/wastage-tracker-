from decimal import Decimal
from uuid import uuid4
from io import BytesIO
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
import hashlib
import hmac
import json
from django.test import override_settings
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from accounts.models import Shop, User
from tracking.models import Item, Wastage, WastageType, Subscription
from tracking.catalogue import seed_shop, CATALOGUE, TYPES

class TrackingTests(APITestCase):
    def setUp(self):
        self.a = Shop.objects.create(name="A")
        self.b = Shop.objects.create(name="B")
        self.owner = User.objects.create_user("owner-a@example.test", "test-password-123!", shop=self.a, name="Owner A", role="owner")
        self.staff = User.objects.create_user("staff-a@example.test", "test-password-123!", shop=self.a, name="Staff A", role="staff")
        self.other_staff = User.objects.create_user("staff-other@example.test", "test-password-123!", shop=self.a, name="Other Staff", role="staff")
        self.other = User.objects.create_user("owner-b@example.test", "test-password-123!", shop=self.b, name="Owner B", role="owner")
        self.item = Item.objects.create(shop=self.a, name_en="Tomato", name_ta="தக்காளி", category="vegetable", cost_price=Decimal("40.25"))
        self.foreign = Item.objects.create(shop=self.b, name_en="Mango", category="fruit", cost_price=Decimal("500"))
        self.type = WastageType.objects.first()
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings_override = override_settings(PRIVATE_PHOTO_ROOT=Path(self.temp.name), PHOTO_BUCKET="", DEBUG=True)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.login(self.owner)

    def login(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")

    def image(self):
        f = BytesIO()
        Image.new("RGB", (100, 100), "green").save(f, format="JPEG")
        return SimpleUploadedFile("proof.jpg", f.getvalue(), content_type="image/jpeg")

    def payload(self, item=None, **kwargs):
        return {"id": str(uuid4()), "item_id": (item or self.item).pk, "wastage_type_id": self.type.pk,
                "weight_kg": "1.250", "weight_source": "manual", **kwargs}

    def entry(self, user, item=None, **kwargs):
        self.login(user)
        return self.client.post("/api/wastage/", self.payload(item, **kwargs), format="json")

    def test_catalogue_seed_and_types_exact(self):
        seed_shop(self.a)
        seed_shop(self.a)
        self.assertEqual(Item.objects.filter(shop=self.a).count(), sum(map(len, CATALOGUE.values())))
        self.assertEqual(Item.objects.get(pk=self.item.pk).cost_price, Decimal("40.25"))
        self.assertEqual(list(WastageType.objects.values_list("name", flat=True)), TYPES)
        self.assertEqual(self.client.post("/api/types/", {"name": "custom"}).status_code, 405)

    def test_item_can_be_created_without_a_saved_rate(self):
        result = self.client.post("/api/items/", {"name_en": "Cucumber", "category": "vegetable", "unit": "kg"}, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.json()["cost_price"], "0.00")
        recorded = self.client.post("/api/wastage/", self.payload(Item.objects.get(pk=result.json()["id"]), cost_per_unit="30.00"), format="json")
        self.assertEqual(recorded.status_code, 201, recorded.data)
        self.assertEqual(recorded.json()["total_cost"], "37.50")

    def test_cross_shop_item_read_edit_delete_photo_create_wastage(self):
        for method, url, data in [
            ("get", f"/api/items/{self.foreign.pk}/", None),
            ("patch", f"/api/items/{self.foreign.pk}/", {"cost_price": "1"}),
            ("delete", f"/api/items/{self.foreign.pk}/", None),
            ("get", f"/api/photos/items/{self.foreign.pk}/", None),
            ("post", "/api/wastage/", self.payload(self.foreign)),
        ]:
            response = getattr(self.client, method)(url, data, format="json")
            self.assertIn(response.status_code, [403, 404], (url, response.data))
        data = self.client.get("/api/items/?shop_id=" + str(self.b.pk)).json()
        self.assertEqual([row["id"] for row in data], [self.item.pk])

    def test_cost_server_calculated_and_duplicate_idempotent(self):
        payload = self.payload(total_cost="0.01", cost_per_unit="40.25", shop_id=self.b.pk)
        response = self.client.post("/api/wastage/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.json()["total_cost"], "50.31")
        self.assertEqual(response.json()["cost_per_unit"], "40.25")
        self.assertEqual(self.client.post("/api/wastage/", payload, format="json").status_code, 200)
        self.assertEqual(Wastage.objects.filter(shop=self.a).count(), 1)

    def test_owner_and_staff_today_price_is_saved(self):
        owner_entry = self.client.post("/api/wastage/", self.payload(weight_kg="2.450", cost_per_unit="40.00"), format="json")
        self.assertEqual(owner_entry.status_code, 201, owner_entry.data)
        self.assertEqual(owner_entry.json()["cost_per_unit"], "40.00")
        self.assertEqual(owner_entry.json()["total_cost"], "98.00")
        self.login(self.staff)
        staff_entry = self.client.post("/api/wastage/", self.payload(cost_per_unit="42.00"), format="json")
        self.assertEqual(staff_entry.status_code, 201, staff_entry.data)
        self.assertEqual(staff_entry.json()["cost_per_unit"], "42.00")
        self.assertEqual(staff_entry.json()["total_cost"], "52.50")
        self.item.cost_price = 0
        self.item.save(update_fields=["cost_price"])
        self.login(self.owner)
        unpriced = self.client.post("/api/wastage/", self.payload(cost_per_unit="42.00"), format="json")
        self.assertEqual(unpriced.status_code, 201, unpriced.data)
        self.assertEqual(unpriced.json()["total_cost"], "52.50")
        self.login(self.staff)
        staff_unpriced = self.client.post("/api/wastage/", self.payload(cost_per_unit="43.00"), format="json")
        self.assertEqual(staff_unpriced.status_code, 201, staff_unpriced.data)
        self.assertEqual(staff_unpriced.json()["total_cost"], "53.75")

    def test_ocr_confirmation_required_photo_and_flag(self):
        payload = self.payload(weight_source="ocr_corrected", weight_ocr_kg="1.200")
        self.assertEqual(self.client.post("/api/wastage/", payload, format="json").status_code, 400)
        good = self.client.post("/api/wastage/", {**payload, "photo": self.image()}, format="multipart")
        self.assertEqual(good.status_code, 201, good.data)
        self.assertTrue(good.json()["corrected"])
        self.assertTrue(Wastage.objects.get(pk=payload["id"]).photo_key)
        photo_response = self.client.get(f"/api/photos/wastage/{payload['id']}/")
        self.assertEqual(photo_response.status_code, 200)
        photo_response.close()

    def test_manual_photo_setting(self):
        self.assertEqual(self.client.patch("/api/shop/", {"require_photo": True}, format="json").status_code, 200)
        self.login(self.staff)
        self.assertEqual(self.client.post("/api/wastage/", self.payload(), format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/wastage/", {**self.payload(), "photo": self.image()}, format="multipart").status_code, 201)

    def test_photo_invalid_and_bad_quantity(self):
        payload = self.payload()
        self.assertEqual(self.client.post("/api/wastage/", {**payload, "photo": SimpleUploadedFile("bad.jpg", b"not an image", content_type="image/jpeg")}, format="multipart").status_code, 400)
        for quantity in ["0", "51", "-1", "abc"]:
            result = self.client.post("/api/wastage/", self.payload(weight_kg=quantity), format="json")
            self.assertEqual(result.status_code, 400)

    def test_staff_permissions_and_recent_only(self):
        own = self.entry(self.staff).json()
        other_staff = self.entry(self.other_staff).json()
        self.login(self.staff)
        self.assertEqual(self.client.get("/api/dashboard/").status_code, 403)
        self.assertEqual(self.client.get("/api/reports/").status_code, 403)
        self.assertEqual(self.client.get("/api/billing/").status_code, 403)
        self.assertEqual(self.client.get("/api/staff/").status_code, 403)
        self.assertEqual(self.client.patch(f"/api/items/{self.item.pk}/", {"cost_price": "1"}, format="json").status_code, 403)
        self.assertEqual(self.client.get(f"/api/wastage/{other_staff['id']}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/wastage/{own['id']}/").status_code, 403)
        Wastage.objects.filter(pk=own["id"]).update(created_at=timezone.now()-timedelta(days=8))
        self.assertEqual(self.client.get("/api/wastage/").json()["count"], 0)

    def test_cross_shop_wastage_and_report_photo_isolation(self):
        self.login(self.other)
        foreign = self.client.post("/api/wastage/", {**self.payload(self.foreign), "photo": self.image()}, format="multipart")
        self.assertEqual(foreign.status_code, 201, foreign.data)
        pk = foreign.json()["id"]
        self.login(self.owner)
        self.assertEqual(self.client.get(f"/api/wastage/{pk}/").status_code, 404)
        self.assertIn(self.client.patch(f"/api/wastage/{pk}/", {"weight_kg":"2"}, format="json").status_code, [403,404])
        self.assertEqual(self.client.delete(f"/api/wastage/{pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/photos/wastage/{pk}/").status_code, 404)
        self.assertEqual(self.client.get("/api/dashboard/?shop_id="+str(self.b.pk)).status_code, 404)
        self.assertEqual(self.client.get("/api/dashboard/").json()["today"]["entries"], 0)
        self.assertEqual(self.client.get("/api/reports/?shop_id="+str(self.b.pk)).status_code, 404)
        self.assertEqual(self.client.get("/api/reports/").json()["entries"], 0)
        self.assertEqual(self.client.get("/api/wastage/").json()["count"], 0)

    def test_storage_counts_are_owner_only_and_shop_scoped(self):
        self.item.photo = "shops/1/items/item.jpg"
        self.item.save(update_fields=["photo"])
        self.foreign.photo = "shops/2/items/item.jpg"
        self.foreign.save(update_fields=["photo"])
        Wastage.objects.create(shop=self.b, item=self.foreign, wastage_type=self.type,
            entered_by=self.other, weight_kg=Decimal("1"), cost_per_unit=Decimal("500"),
            total_cost=Decimal("500"), photo_key="shops/2/wastage/proof.jpg")
        own = self.client.get("/api/cloud-storage/")
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.json()["product_photo_count"], 1)
        self.assertEqual(own.json()["proof_photo_count"], 0)
        self.login(self.staff)
        self.assertEqual(self.client.get("/api/cloud-storage/").status_code, 403)

    def test_exports_are_owner_only_shop_scoped_and_excel_opens(self):
        self.entry(self.owner)
        self.entry(self.other, self.foreign)
        self.login(self.owner)
        csv_response = self.client.get("/api/exports/wastage/?file=csv")
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn(b"Tomato", csv_response.content)
        self.assertNotIn(b"Mango", csv_response.content)
        xlsx_response = self.client.get("/api/exports/wastage/?file=xlsx")
        self.assertEqual(xlsx_response.status_code, 200)
        from openpyxl import load_workbook
        sheet = load_workbook(BytesIO(xlsx_response.content), read_only=True).active
        self.assertEqual(len(list(sheet.values)), 2)
        self.login(self.staff)
        self.assertEqual(self.client.get("/api/exports/wastage/").status_code, 403)

    def test_reports_cost_and_manual_share(self):
        self.entry(self.owner)
        report = self.client.get("/api/reports/").json()
        self.assertEqual(Decimal(report["total"]), Decimal("50.31"))
        self.assertEqual(report["manual_share"], 100)
        self.assertEqual(report["by_item"][0]["label"], "Tomato")
        self.assertEqual(report["by_type"][0]["share"], 100)
        self.assertEqual(self.client.get("/api/dashboard/").json()["today"]["entries"], 1)

    def test_staff_management_isolation(self):
        self.assertEqual(self.client.get(f"/api/staff/{self.other.pk}/").status_code, 404)
        self.other_staff.delete()
        created = self.client.post("/api/staff/", {"name":"New staff", "email":"new@example.test", "password":"StrongPass!234", "shop_id":self.b.pk, "role":"owner"}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        new = User.objects.get(email="new@example.test")
        self.assertEqual(new.shop_id, self.a.pk)
        self.assertEqual(new.role, "staff")
        self.assertTrue(new.check_password("StrongPass!234"))

    def test_billing_isolation_and_bad_webhook_signature(self):
        Subscription.objects.create(shop=self.b, razorpay_subscription_id="sub_foreign", status="active")
        self.assertIsNone(self.client.get("/api/billing/").json()["subscription"])
        self.assertEqual(self.client.post("/api/billing/verify/", {"razorpay_subscription_id":"sub_foreign","razorpay_payment_id":"pay","razorpay_signature":"sig"}, format="json").status_code, 404)
        with override_settings(RAZORPAY_WEBHOOK_SECRET="test-only"):
            self.assertEqual(self.client.post("/api/billing/webhook/", {}, format="json", HTTP_X_RAZORPAY_SIGNATURE="bad").status_code, 400)

    def test_authenticated_webhook_updates_only_mapped_shop(self):
        sub=Subscription.objects.create(shop=self.a,razorpay_subscription_id="sub_a")
        payload=json.dumps({"payload":{"subscription":{"entity":{"id":"sub_a","notes":{"shop_id":self.b.id}}}}}).encode()
        sig=hmac.new(b"test-only",payload,hashlib.sha256).hexdigest()
        with override_settings(RAZORPAY_WEBHOOK_SECRET="test-only"), patch("tracking.billing.client") as gateway:
            gateway.return_value.subscription.fetch.return_value={"id":"sub_a","status":"active"}
            self.assertEqual(self.client.post("/api/billing/webhook/",payload,content_type="application/json",HTTP_X_RAZORPAY_SIGNATURE=sig).status_code,200)
        self.a.refresh_from_db();self.b.refresh_from_db();sub.refresh_from_db()
        self.assertEqual(self.a.plan_status,"active")
        self.assertEqual(self.b.plan_status,"pending")
        self.assertEqual(sub.status,"active")

    def test_piece_quantity_and_price_requirement(self):
        piece = Item.objects.create(shop=self.a, name_en="Coconut", category="fruit", unit="piece", cost_price=Decimal("20"))
        self.assertEqual(self.client.post("/api/wastage/",self.payload(piece,weight_kg="1.5"),format="json").status_code,400)
        good = self.client.post("/api/wastage/",self.payload(piece,weight_kg="3"),format="json")
        self.assertEqual(good.status_code,201)
        self.assertEqual(good.json()["total_cost"],"60.00")
        self.item.cost_price=0;self.item.save()
        self.assertEqual(self.client.post("/api/wastage/",self.payload(),format="json").status_code,400)

    def test_subscription_enforcement(self):
        with override_settings(ENFORCE_SUBSCRIPTION=True):
            self.assertEqual(self.client.post("/api/wastage/",self.payload(),format="json").status_code,403)
            self.a.plan_status="active";self.a.save()
            self.assertEqual(self.client.post("/api/wastage/",self.payload(),format="json").status_code,201)

    def test_photo_has_no_exif_and_gallery_filter(self):
        exif=Image.Exif();exif[271]="Private camera metadata"
        f=BytesIO();Image.new("RGB",(20,20),"blue").save(f,format="JPEG",exif=exif)
        result=self.client.post("/api/wastage/",{**self.payload(),"photo":SimpleUploadedFile("proof.jpg",f.getvalue(),content_type="image/jpeg")},format="multipart")
        self.assertEqual(result.status_code,201,result.data)
        entry=Wastage.objects.get(pk=result.json()["id"])
        with Image.open(Path(self.temp.name)/entry.photo_key) as image: self.assertFalse(image.getexif())
        self.client.post("/api/wastage/",self.payload(),format="json")
        self.assertEqual(self.client.get("/api/wastage/?photo=1").json()["count"],1)

    @override_settings(RAZORPAY_MONTHLY_PLAN_ID="plan_month")
    def test_owner_creates_subscription_for_own_shop(self):
        with patch("tracking.billing.client") as gateway:
            gateway.return_value.plan.fetch.return_value={"id":"plan_month","period":"monthly","interval":1,"item":{"amount":9900,"currency":"INR"}}
            gateway.return_value.subscription.create.return_value={"id":"sub_new","status":"created","short_url":"https://rzp.io/test"}
            result=self.client.post("/api/billing/create/",{"shop_id":self.b.pk},format="json")
            self.assertEqual(result.status_code,200,result.data)
            self.assertEqual(Subscription.objects.get(razorpay_subscription_id="sub_new").shop_id,self.a.pk)
            self.assertEqual(result.json()["checkout_url"],"https://rzp.io/test")

    def test_payment_signature_is_verified_before_status_change(self):
        Subscription.objects.create(shop=self.a,razorpay_subscription_id="sub_a")
        body={"razorpay_subscription_id":"sub_a","razorpay_payment_id":"pay_a","razorpay_signature":"invalid"}
        with override_settings(RAZORPAY_KEY_SECRET="test-only"), patch("tracking.billing.client") as gateway:
            self.assertEqual(self.client.post("/api/billing/verify/",body,format="json").status_code,400)
            gateway.return_value.subscription.fetch.assert_not_called()
            body["razorpay_signature"]=hmac.new(b"test-only",b"pay_a|sub_a",hashlib.sha256).hexdigest()
            gateway.return_value.subscription.fetch.return_value={"id":"sub_a","status":"active"}
            self.assertEqual(self.client.post("/api/billing/verify/",body,format="json").status_code,200)
        self.a.refresh_from_db();self.assertEqual(self.a.plan_status,"active")

    def test_signed_s3_urls_issued_only_for_owned_photos(self):
        self.item.photo="shops/a/items/item.jpg";self.item.save()
        self.foreign.photo="shops/b/items/item.jpg";self.foreign.save()
        with override_settings(PHOTO_BUCKET="private-test-bucket"),patch("tracking.photos.s3_client") as client:
            client.return_value.generate_presigned_url.return_value="https://example.test/short-lived"
            own=self.client.get(f"/api/items/{self.item.pk}/")
            self.assertEqual(own.status_code,200)
            self.assertEqual(own.json()["photo_url"],"https://example.test/short-lived")
            self.assertNotIn("photo",own.json())
            client.return_value.generate_presigned_url.assert_called_once_with("get_object",Params={"Bucket":"private-test-bucket","Key":self.item.photo},ExpiresIn=300)
            self.assertEqual(self.client.get(f"/api/items/{self.foreign.pk}/").status_code,404)
            self.assertEqual(client.return_value.generate_presigned_url.call_count,1)
