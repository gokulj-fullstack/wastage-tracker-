from unittest.mock import patch
from django.core import mail, signing
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from accounts.models import Shop, User
from accounts.onboarding import SALT
from tracking.models import Item, Subscription

@override_settings(DEBUG=True, PUBLIC_SIGNUP_ENABLED=True, SIGNUP_REQUIRE_EMAIL=False, RAZORPAY_MONTHLY_PLAN_ID="plan_month", RAZORPAY_YEARLY_PLAN_ID="plan_year")
class OnboardingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.c=APIClient()
        self.body={"shop_name":"Fresh Market","name":"Gokul","email":"fresh@example.test","phone":"+919876543210","address":"Market Road","password":"StrongPass!7924","seed_catalogue":True,"accept_legal":True,"legal_version":"development-draft-v1"}
    def register(self,**extra):
        return self.c.post("/api/auth/signup/",{**self.body,**extra},format="json")
    def login(self):
        r=self.c.post("/api/auth/login/",{"email":self.body["email"],"password":self.body["password"]},format="json")
        self.assertEqual(r.status_code,200,r.data)
        self.c.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["access"])
        return User.objects.get(email=self.body["email"])
    def test_owner_signup_creates_only_new_tenant_with_pending_status(self):
        existing=Shop.objects.create(name="Existing shop")
        result=self.register(shop_id=existing.id,role="staff",plan_status="active")
        self.assertEqual(result.status_code,201,result.data)
        user=self.login()
        self.assertEqual(user.role,"owner")
        self.assertNotEqual(user.shop_id,existing.id)
        self.assertEqual(user.shop.plan_status,"pending")
        self.assertEqual(user.shop.phone,self.body["phone"])
        self.assertGreater(Item.objects.filter(shop=user.shop).count(),100)
        self.assertEqual(Item.objects.filter(shop=existing).count(),0)
        self.assertIsNone(self.c.get("/api/billing/").data["subscription"])
        self.assertEqual(self.c.get("/api/auth/me/").data["plan_status"],"pending")
    def test_duplicate_and_weak_password_no_orphan_shop(self):
        self.assertEqual(self.register(password="password123").status_code,400)
        self.assertEqual(Shop.objects.count(),0)
        self.assertEqual(self.register(seed_catalogue=False).status_code,201)
        self.assertEqual(self.register(email="FRESH@EXAMPLE.TEST").status_code,400)
        self.assertEqual(Shop.objects.count(),1)
        self.assertEqual(Item.objects.count(),0)
    @override_settings(PUBLIC_SIGNUP_ENABLED=False)
    def test_provisioning_can_be_disabled(self):
        self.assertEqual(self.register().status_code,403)
    @override_settings(SIGNUP_REQUIRE_EMAIL=True,PUBLIC_WEB_URL="https://example.test",EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",EMAIL_HOST="mail.example.test",DEFAULT_FROM_EMAIL="support@example.test")
    def test_email_verification_required_and_one_time(self):
        r=self.register();self.assertEqual(r.status_code,201,r.data);self.assertTrue(r.data["verification_required"])
        user=User.objects.get(email=self.body["email"])
        self.assertFalse(user.is_active);self.assertEqual(len(mail.outbox),1)
        self.assertEqual(self.c.post("/api/auth/login/",{"email":user.email,"password":self.body["password"]},format="json").status_code,403)
        token=mail.outbox[0].body.split("#verify=")[1].split(" ")[0]
        self.assertEqual(self.c.post("/api/auth/verify-email/",{"token":"bad"},format="json").status_code,400)
        self.assertEqual(self.c.post("/api/auth/verify-email/",{"token":token},format="json").status_code,200)
        self.login();user.refresh_from_db();self.assertFalse(user.signup_verification_pending)
        user.is_active=False;user.save(update_fields=["is_active"])
        self.c.credentials()
        self.assertEqual(self.c.post("/api/auth/verify-email/",{"token":token},format="json").status_code,400)
    @override_settings(SIGNUP_REQUIRE_EMAIL=True,PUBLIC_WEB_URL="",EMAIL_HOST="")
    def test_mail_failure_rolls_back(self):
        self.assertEqual(self.register().status_code,503);self.assertFalse(Shop.objects.exists())
    def test_yearly_checkout_uses_configured_price_and_verified_status(self):
        self.assertEqual(self.register().status_code,201);user=self.login()
        def plan(ident):
            return {"id":ident,"period":"monthly" if ident=="plan_month" else "yearly","interval":1,"item":{"amount":99900 if ident=="plan_month" else 999900,"currency":"INR"}}
        with patch("tracking.billing.client") as mocked:
            gateway=mocked.return_value
            gateway.plan.fetch.side_effect=plan
            plans=self.c.get("/api/billing/plans/").data["plans"]
            self.assertEqual(plans[1]["amount_minor"],999900)
            gateway.subscription.create.return_value={"id":"sub_year","status":"created","short_url":"https://rzp.io/test"}
            r=self.c.post("/api/billing/create/",{"plan":"yearly","price":1,"plan_id":"attacker","plan_status":"active"},format="json")
            self.assertEqual(r.status_code,200,r.data);self.assertEqual(r.data["plan_code"],"yearly")
            self.assertEqual(gateway.subscription.create.call_args.args[0]["plan_id"],"plan_year")
            user.shop.refresh_from_db();self.assertEqual(user.shop.plan_status,"created")
            gateway.subscription.fetch.return_value={"id":"sub_year","status":"created","short_url":"https://rzp.io/test"}
            self.assertEqual(self.c.post("/api/billing/create/",{"plan":"monthly"},format="json").data["checkout_url"],None)
            self.c.post("/api/billing/create/",{"plan":"yearly"},format="json")
            self.assertEqual(gateway.subscription.create.call_count,1)
            gateway.subscription.fetch.return_value={"id":"sub_year","status":"active"}
            self.assertEqual(self.c.post("/api/billing/refresh/",{},format="json").data["status"],"active")
            user.shop.refresh_from_db();self.assertEqual(user.shop.plan_status,"active")
    def test_membership_api_is_owner_only(self):
        self.register();owner=self.login()
        staff=User.objects.create_user("staff@example.test","StrongPass!782",shop=owner.shop,name="Staff")
        self.c.force_authenticate(staff)
        for path in ("plans/",""):
            self.assertEqual(self.c.get("/api/billing/"+path).status_code,403)
        self.assertEqual(self.c.post("/api/billing/create/",{"plan":"yearly"},format="json").status_code,403)
        self.assertEqual(self.c.post("/api/billing/refresh/",{},format="json").status_code,403)

    @override_settings(RAZORPAY_MONTHLY_PLAN_ID="", RAZORPAY_PLAN_ID="")
    def test_missing_plan_cannot_create_even_with_legacy_default(self):
        self.register()
        self.login()
        with patch("tracking.billing.client") as gateway:
            self.assertEqual(self.c.post("/api/billing/create/", {}, format="json").status_code, 400)
            gateway.assert_not_called()
        self.assertFalse(Subscription.objects.exists())

    def test_expired_provider_subscription_can_be_replaced_immediately(self):
        self.register()
        owner = self.login()
        old = Subscription.objects.create(shop=owner.shop, razorpay_subscription_id="sub_old", status="created", plan_code="monthly")
        with patch("tracking.billing.client") as mocked:
            gateway = mocked.return_value
            gateway.subscription.fetch.return_value = {"id":"sub_old","status":"expired"}
            gateway.plan.fetch.return_value = {"id":"plan_year","period":"yearly","interval":1,"item":{"amount":99900,"currency":"INR"}}
            gateway.subscription.create.return_value = {"id":"sub_new","status":"created","short_url":"https://rzp.io/test"}
            r = self.c.post("/api/billing/create/", {"plan":"yearly"}, format="json")
            self.assertEqual(r.status_code, 200, r.data)
            self.assertEqual(r.data["checkout_url"], "https://rzp.io/test")
            gateway.subscription.create.assert_called_once()
        old.refresh_from_db()
        self.assertEqual(old.status, "expired")
        self.assertEqual(Subscription.objects.get(razorpay_subscription_id="sub_new").shop_id, owner.shop_id)

    def test_rejects_wrong_provider_plan_and_unsafe_checkout_url(self):
        self.register()
        self.login()
        with patch("tracking.billing.client") as mocked:
            gateway = mocked.return_value
            gateway.plan.fetch.return_value = {"id":"plan_month","period":"yearly","interval":1,"item":{"amount":9900,"currency":"INR"}}
            self.assertEqual(self.c.post("/api/billing/create/", {}, format="json").status_code,503)
            gateway.subscription.create.assert_not_called()
            gateway.plan.fetch.return_value["period"] = "monthly"
            gateway.subscription.create.return_value = {"id":"sub_new","status":"created","short_url":"https://razorpay.com.attacker.test/"}
            r = self.c.post("/api/billing/create/", {}, format="json")
            self.assertEqual(r.status_code,200)
            self.assertIsNone(r.data["checkout_url"])

    @override_settings(DEBUG=False, RAZORPAY_KEY_ID="rzp_test_dummy", RAZORPAY_KEY_SECRET="dummy")
    def test_production_rejects_test_keys(self):
        from tracking.billing import client, GatewayUnavailable
        with patch("tracking.billing.razorpay.Client") as init:
            with self.assertRaises(GatewayUnavailable):
                client()
            init.assert_not_called()

    @override_settings(DEBUG=True, RAZORPAY_KEY_ID="rzp_live_dummy", RAZORPAY_KEY_SECRET="dummy")
    def test_development_rejects_live_keys(self):
        from tracking.billing import client, GatewayUnavailable
        with patch("tracking.billing.razorpay.Client") as init:
            with self.assertRaises(GatewayUnavailable):
                client()
            init.assert_not_called()
