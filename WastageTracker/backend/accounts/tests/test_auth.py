from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APITestCase
from accounts.models import Shop, User


class AuthenticationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.a = Shop.objects.create(name="Shop A")
        self.b = Shop.objects.create(name="Shop B")
        self.password = "testing-only!Password123"
        self.owner = User.objects.create_user("owner@example.test", self.password, shop=self.a, name="Owner A", role="owner")
        self.staff = User.objects.create_user("staff@example.test", self.password, shop=self.a, name="Staff A", role="staff")
        self.other = User.objects.create_user("other@example.test", self.password, shop=self.b, name="Owner B", role="owner")

    def login(self, user):
        result = self.client.post(reverse("login"), {"email": user.email, "password": self.password}, format="json")
        self.assertEqual(result.status_code, 200)
        return result.json()

    def authorize(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_owner_and_staff_can_login(self):
        for user in [self.owner, self.staff]:
            tokens = self.login(user)
            self.assertEqual(tokens["user"]["shop_id"], self.a.id)
            self.assertEqual(tokens["user"]["role"], user.role)
            self.assertNotIn("password", tokens["user"])

    def test_wrong_password_and_lockout(self):
        for _ in range(5):
            result = self.client.post(reverse("login"), {"email": self.owner.email, "password": "wrong"}, format="json")
            self.assertIn(result.status_code, [401, 403])
        result = self.client.post(reverse("login"), {"email": self.owner.email, "password": self.password}, format="json")
        self.assertEqual(result.status_code, 429)

    def test_disabled_account_cannot_login(self):
        self.staff.is_active = False
        self.staff.save()
        self.assertIn(self.client.post(reverse("login"), {"email": self.staff.email, "password": self.password}, format="json").status_code, [401, 403])

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get(reverse("me")).status_code, 401)

    def test_me_cannot_switch_shop_with_query_params(self):
        tokens = self.login(self.owner)
        self.authorize(tokens["access"])
        data = self.client.get(reverse("me"), {"shop_id": self.b.id, "user_id": self.other.id}).json()
        self.assertEqual(data["shop_id"], self.a.id)
        self.assertEqual(data["id"], self.owner.id)
        self.assertEqual(data["shop_name"], self.a.name)

    def test_login_ignores_caller_supplied_shop(self):
        result = self.client.post(reverse("login"), {
            "email": self.owner.email, "password": self.password, "shop_id": self.b.id,
        }, format="json")
        self.assertEqual(result.json()["user"]["shop_id"], self.a.id)

    def test_refresh_rotation_invalidates_old_token(self):
        old = self.login(self.owner)["refresh"]
        refreshed = self.client.post(reverse("refresh"), {"refresh": old}, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.assertNotEqual(refreshed.json()["refresh"], old)
        self.assertEqual(self.client.post(reverse("refresh"), {"refresh": old}, format="json").status_code, 401)

    def test_logout_cross_shop_refresh_forbidden(self):
        a_tokens = self.login(self.owner)
        b_tokens = self.login(self.other)
        self.authorize(a_tokens["access"])
        self.assertEqual(self.client.post(reverse("logout"), {"refresh": b_tokens["refresh"]}, format="json").status_code, 403)
        self.client.credentials()
        self.assertEqual(self.client.post(reverse("refresh"), {"refresh": b_tokens["refresh"]}, format="json").status_code, 200)

    def test_logout_revokes_refresh(self):
        tokens = self.login(self.owner)
        self.authorize(tokens["access"])
        self.assertEqual(self.client.post(reverse("logout"), {"refresh": tokens["refresh"]}, format="json").status_code, 204)
        self.client.credentials()
        self.assertEqual(self.client.post(reverse("refresh"), {"refresh": tokens["refresh"]}, format="json").status_code, 401)

    def test_tampered_refresh_cannot_authenticate(self):
        token = self.login(self.owner)["refresh"]
        pos = token.rfind(".") + 1
        invalid = token[:pos] + ("a" if token[pos] != "a" else "b") + token[pos+1:]
        self.assertEqual(self.client.post(reverse("refresh"), {"refresh": invalid}, format="json").status_code, 401)
