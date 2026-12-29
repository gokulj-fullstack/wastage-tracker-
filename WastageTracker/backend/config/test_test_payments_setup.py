from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from config.payment_env import read_payment_env
from setup_test_payments import setup, SetupError


class TestPaymentProvisioning(TestCase):
    def test_creates_and_reuses_plans(self):
        rows = []
        def api(path, data=None):
            if path.startswith("plans?"):
                return {"items": rows}
            if data:
                row = {**data, "id": f"plan_{len(rows)+1}"}
                rows.append(row)
                return row
            return next(row for row in rows if row["id"] == path.split("/")[-1])
        with TemporaryDirectory() as d, patch.dict("os.environ", {}, clear=True):
            p = Path(d) / "keys.env"
            p.write_text("RAZORPAY_KEY_ID=rzp_test_dummy\nRAZORPAY_KEY_SECRET=dummy\n")
            setup(p, make_gateway=lambda k, s: api)
            result = read_payment_env(p)
            self.assertEqual(result["RAZORPAY_MONTHLY_PLAN_ID"], "plan_1")
            self.assertEqual(result["RAZORPAY_YEARLY_PLAN_ID"], "plan_2")
            self.assertEqual(rows[0]["item"]["amount"], 9900)
            self.assertEqual(rows[1]["item"]["amount"], 99900)
            self.assertTrue(result["RAZORPAY_WEBHOOK_SECRET"])
            setup(p, make_gateway=lambda k, s: api)
            self.assertEqual(len(rows), 2)
            self.assertEqual(read_payment_env(p), result)

    def test_live_rejected_before_gateway(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "keys.env"
            p.write_text("RAZORPAY_KEY_ID=rzp_live_dummy\nRAZORPAY_KEY_SECRET=dummy\n")
            with self.assertRaises(SetupError):
                setup(p, make_gateway=lambda *args: self.fail("Contacted gateway"))

    def test_failed_auth_does_not_change_config(self):
        def api(*args):
            raise SetupError("Authorization failed")
        with TemporaryDirectory() as d, patch.dict("os.environ", {}, clear=True):
            p = Path(d) / "keys.env"
            original = "RAZORPAY_KEY_ID=rzp_test_dummy\nRAZORPAY_KEY_SECRET=dummy\n"
            p.write_text(original)
            with self.assertRaises(SetupError):
                setup(p, make_gateway=lambda k, s: api)
            self.assertEqual(p.read_text(), original)

    def test_check_only_never_writes_or_creates(self):
        from setup_test_payments import check_only
        from unittest.mock import Mock
        with TemporaryDirectory() as d:
            p = Path(d) / "keys.env"
            original = "RAZORPAY_KEY_ID=rzp_test_dummy\nRAZORPAY_KEY_SECRET=dummy\n"
            p.write_text(original)
            api = Mock(return_value={"items":[]})
            with self.assertRaises(SetupError):
                check_only(p, make_gateway=lambda *args: api)
            api.assert_called_once_with("plans?count=1&skip=0")
            self.assertEqual(p.read_text(), original)
