from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .payment_env import read_payment_env, payment_value


class PaymentEnvTests(TestCase):
    def test_missing_file_is_optional(self):
        with TemporaryDirectory() as d:
            self.assertEqual(read_payment_env(Path(d) / "missing.env"), {})

    def test_upload_format_bom_quotes_and_allowlist(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "razorpay-keys.env"
            path.write_text(
                '\ufeff# comment\nRAZORPAY_KEY_ID=rzp_test_example\n'
                'export RAZORPAY_KEY_SECRET="example=secret"\n'
                'RAZORPAY_MONTHLY_PLAN_ID=plan_month\nDJANGO_DEBUG=0\n',
                encoding="utf-8",
            )
            self.assertEqual(read_payment_env(path), {
                "RAZORPAY_KEY_ID": "rzp_test_example",
                "RAZORPAY_KEY_SECRET": "example=secret",
                "RAZORPAY_MONTHLY_PLAN_ID": "plan_month",
            })

    def test_explicit_environment_overrides_file(self):
        key = "RAZORPAY_KEY_SECRET"
        self.assertEqual(payment_value(key, {key: "override"}, {key: "local"}), "override")
        self.assertEqual(payment_value(key, {key: ""}, {key: "local"}), "")
        self.assertEqual(payment_value(key, {}, {key: "local"}), "local")
        self.assertEqual(payment_value(key, {}, {}, "default"), "default")

    def test_no_shell_or_variable_interpolation(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "keys.env"
            path.write_text("RAZORPAY_KEY_SECRET=$(not-executed)\n")
            self.assertEqual(read_payment_env(path)["RAZORPAY_KEY_SECRET"], "$(not-executed)")

    def test_invalid_or_duplicate_key_rejected_without_echoing_secret(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "keys.env"
            for contents in (
                'RAZORPAY_KEY_SECRET="sensitive-example\n',
                "RAZORPAY_KEY_SECRET=sensitive-example\nRAZORPAY_KEY_SECRET=other\n",
            ):
                path.write_text(contents)
                with self.assertRaisesRegex(ValueError, r"Invalid or duplicate Razorpay setting on line \d+\.$"):
                    read_payment_env(path)
