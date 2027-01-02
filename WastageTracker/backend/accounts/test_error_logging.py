from unittest.mock import patch

from django.test import TestCase
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework.test import APIClient


class AuthExceptionHandlingTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_redis_failure_on_login_fails_closed_with_safe_503_and_traceback_log(self):
        secret_pw = "UltraSecretPassword!99"
        with (
            patch("rest_framework.throttling.SimpleRateThrottle.cache.get", side_effect=RedisConnectionError("down")),
            self.assertLogs("common.errors", level="ERROR") as logs,
        ):
            res = self.client.post(
                "/api/auth/login/",
                {"email": "private-user@example.test", "password": secret_pw},
                format="json",
            )

        self.assertEqual(res.status_code, 503)
        self.assertEqual(
            res.json(),
            {"detail": "Service temporarily unavailable. Please try again shortly."},
        )
        combined = "\n".join(logs.output)
        self.assertIn("Unhandled API exception", combined)
        self.assertIn("method=POST path=/api/auth/login/ view=LoginView error_type=ConnectionError", combined)
        self.assertIn("Traceback", combined)
        # Ensure zero sensitive request data appears in server logs or response.
        self.assertNotIn(secret_pw, combined)
        self.assertNotIn("private-user@example.test", combined)
        self.assertNotIn("Traceback", res.content.decode("utf-8"))

    def test_unhandled_error_returns_safe_json_500_without_traceback_or_pii(self):
        secret_pw = "AnotherSecretPassword!88"
        with (
            patch("accounts.views.cache.get", side_effect=RuntimeError("boom")),
            self.assertLogs("common.errors", level="ERROR") as logs,
        ):
            res = self.client.post(
                "/api/auth/login/",
                {"email": "private-user2@example.test", "password": secret_pw},
                format="json",
            )

        self.assertEqual(res.status_code, 500)
        self.assertEqual(res.json(), {"detail": "Internal server error."})
        combined = "\n".join(logs.output)
        self.assertIn("error_type=RuntimeError", combined)
        self.assertIn("Traceback", combined)
        self.assertNotIn(secret_pw, combined)
        self.assertNotIn("private-user2@example.test", combined)
        self.assertNotIn("boom", res.content.decode("utf-8"))
        self.assertNotIn("Traceback", res.content.decode("utf-8"))

    def test_method_not_allowed_unchanged_when_cache_healthy(self):
        res = self.client.get("/api/auth/login/")
        self.assertEqual(res.status_code, 405)
