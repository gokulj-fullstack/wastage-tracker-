from unittest.mock import patch
from django.core import mail
from django.core.cache import cache
from django.test import TestCase,override_settings
from rest_framework.test import APIClient
from accounts.models import User,Shop
from tracking.models import Subscription
from retail.models import Device

class AccountActionTests(TestCase):
    def setUp(self):
        cache.clear();self.shop=Shop.objects.create(name="Shop A");self.other=Shop.objects.create(name="Shop B")
        self.owner=User.objects.create_user("owner@qa.test","StrongPass!726",shop=self.shop,name="Owner",role="owner")
        self.staff=User.objects.create_user("staff@qa.test","StrongPass!726",shop=self.shop,name="Staff")
        self.other_owner=User.objects.create_user("other@qa.test","StrongPass!726",shop=self.other,name="Other",role="owner")
        self.c=APIClient()
    def login(self,user=None,password="StrongPass!726"):
        self.c.credentials();r=self.c.post("/api/auth/login/",{"email":(user or self.owner).email,"password":password},format="json");self.assertEqual(r.status_code,200,r.data);self.c.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["access"]);return r.data
    def post(self,path,body):return self.c.post("/api/auth/"+path,body,format="json")
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",EMAIL_HOST="mail.test",DEFAULT_FROM_EMAIL="mail@qa.test",PUBLIC_WEB_URL="https://example.test")
    def test_recovery_generic_and_single_use_revokes_sessions(self):
        old=self.login();self.c.credentials()
        unknown=self.post("forgot-password/",{"email":"unknown@qa.test"})
        known=self.post("forgot-password/",{"email":self.owner.email})
        self.assertEqual(known.data,unknown.data);self.assertEqual(len(mail.outbox),1)
        uid,token=mail.outbox[0].body.split("#reset=")[1].split(".")
        d={"uid":uid,"token":token,"password":"ReplacementPass!8274"}
        self.assertEqual(self.post("reset-password/",d).status_code,200)
        self.assertEqual(self.post("reset-password/",d).status_code,400)
        self.assertNotEqual(self.post("refresh/",{"refresh":old["refresh"]}).status_code,200)
        self.c.credentials(HTTP_AUTHORIZATION="Bearer "+old["access"])
        self.assertNotEqual(self.c.get("/api/auth/me/").status_code,200)
        self.login(password=d["password"])
    def test_change_password_requires_current_and_revoke_tokens(self):
        old=self.login()
        self.assertEqual(self.post("change-password/",{"current_password":"wrong","password":"ReplacementPass!8274"}).status_code,400)
        self.assertEqual(self.post("change-password/",{"current_password":"StrongPass!726","password":"ReplacementPass!8274"}).status_code,200)
        self.c.credentials();self.assertNotEqual(self.post("refresh/",{"refresh":old["refresh"]}).status_code,200)
        self.login(password="ReplacementPass!8274")
    def test_shop_edit_owner_only_and_identity_fields_ignored(self):
        self.login()
        r=self.c.patch("/api/shop/",{"name":"New name","phone":"+919876543210","address":"Market Road","shop_id":self.other.pk,"plan_status":"active"},format="json")
        self.assertEqual(r.status_code,200,r.data);self.shop.refresh_from_db();self.other.refresh_from_db()
        self.assertEqual(self.shop.name,"New name");self.assertEqual(self.shop.plan_status,"pending");self.assertEqual(self.other.name,"Shop B")
        self.login(self.staff);self.assertEqual(self.c.patch("/api/shop/",{"name":"bad"},format="json").status_code,403)
    def test_closure_requires_cancel_revokes_shop_and_other_shop_unaffected(self):
        self.login();sub=Subscription.objects.create(shop=self.shop,razorpay_subscription_id="sub_a",status="active")
        dev=Device.objects.create(shop=self.shop,name="Test",transport="file",token_hash="x"*64,auto_sync=True)
        d={"confirmation":"CLOSE SHOP","password":"StrongPass!726"}
        self.assertEqual(self.post("close-account/",d).status_code,400)
        sub.status="cancelled";sub.save()
        self.assertEqual(self.post("close-account/",d).status_code,200)
        self.shop.refresh_from_db();self.staff.refresh_from_db();self.owner.refresh_from_db();self.other_owner.refresh_from_db();dev.refresh_from_db()
        self.assertIsNotNone(self.shop.closed_at);self.assertFalse(self.staff.is_active);self.assertFalse(self.owner.is_active);self.assertTrue(self.other_owner.is_active);self.assertEqual(dev.token_hash,"")
        self.assertNotEqual(self.c.get("/api/auth/me/").status_code,200)
    def test_staff_self_closure_only(self):
        self.login(self.staff)
        self.assertEqual(self.post("close-account/",{"password":"StrongPass!726","confirmation":"CLOSE ACCOUNT"}).status_code,200)
        self.staff.refresh_from_db();self.owner.refresh_from_db();self.shop.refresh_from_db()
        self.assertFalse(self.staff.is_active);self.assertTrue(self.owner.is_active);self.assertIsNone(self.shop.closed_at)
        self.login();self.assertEqual(self.c.patch(f"/api/staff/{self.staff.id}/",{"is_active":True},format="json").status_code,400)
    @override_settings(DEBUG=True,PUBLIC_SIGNUP_ENABLED=True,SIGNUP_REQUIRE_EMAIL=False)
    def test_legal_consent_required_versioned(self):
        d={"shop_name":"Fresh","name":"Fresh Owner","email":"fresh@qa.test","password":"StrongPass!7284","accept_legal":False,"legal_version":"development-draft-v1","seed_catalogue":False}
        self.assertEqual(self.post("signup/",d).status_code,400)
        d["accept_legal"]=True;d["legal_version"]="stale";self.assertEqual(self.post("signup/",d).status_code,400)
        d["legal_version"]=self.c.get("/api/auth/legal/").data["version"];self.assertEqual(self.post("signup/",d).status_code,201)
        user=User.objects.get(email=d["email"]);self.assertIsNotNone(user.legal_accepted_at);self.assertEqual(user.legal_version,d["legal_version"])
    def test_manage_and_invoice_tenant_isolation(self):
        self.login()
        sub=Subscription.objects.create(shop=self.shop,razorpay_subscription_id="sub_a",status="active")
        other=Subscription.objects.create(shop=self.other,razorpay_subscription_id="sub_b",status="active")
        self.assertEqual(self.c.get("/api/billing/invoices/?subscription="+str(other.pk)).status_code,404)
        with patch("tracking.billing.client") as mock:
            gateway=mock.return_value
            gateway.subscription.fetch.side_effect=[{"id":"sub_a","status":"active"},{"id":"sub_a","status":"paused"}]
            r=self.c.post("/api/billing/manage/",{"action":"pause","password":"StrongPass!726","confirm":True,"subscription":other.pk},format="json")
            self.assertEqual(r.status_code,200,r.data);gateway.subscription.pause.assert_called_once_with("sub_a",{"pause_at":"now"})
            self.shop.refresh_from_db();other.refresh_from_db();self.assertEqual(self.shop.plan_status,"paused");self.assertEqual(other.status,"active")
            gateway.invoice.all.return_value={"items":[{"id":"inv_a","subscription_id":"sub_a","amount":1000,"status":"paid","short_url":"https://rzp.io/ok","currency":"INR"},{"id":"inv_b","subscription_id":"sub_b","short_url":"https://rzp.io/other"}]}
            r=self.c.get("/api/billing/invoices/");self.assertEqual(r.status_code,200,r.data);self.assertEqual([x["id"] for x in r.data["invoices"]],["inv_a"])
            gateway.invoice.all.assert_called_once_with({"subscription_id":"sub_a","count":20,"skip":0})
        self.login(self.staff);self.assertEqual(self.c.get("/api/billing/invoices/").status_code,403)
