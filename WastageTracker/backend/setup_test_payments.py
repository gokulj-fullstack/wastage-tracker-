"""One-time test-mode plan provisioning. Never creates subscriptions or payments."""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler

from config.payment_env import read_payment_env

BASE = Path(__file__).resolve().parent
CONFIG = BASE / "razorpay-keys.env"


class SetupError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def gateway(key, secret):
    if not key.startswith("rzp_test_") or not secret:
        raise SetupError("Valid Razorpay test-mode keys are required. Live keys are refused.")
    auth = base64.b64encode(f"{key}:{secret}".encode()).decode()
    opener = build_opener(NoRedirect())

    def call(path, payload=None):
        req = Request("https://api.razorpay.com/v1/" + path,
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={"Authorization": "Basic " + auth,
                               "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with opener.open(req, timeout=20) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 401:
                raise SetupError("Authentication was not confirmed (HTTP 401). Check the test key pair and network, then retry.") from None
            raise SetupError(f"Razorpay request failed (HTTP {exc.code}). Check the test dashboard before retrying.") from None
        except (URLError, TimeoutError, ValueError):
            raise SetupError("Razorpay request could not be confirmed. Retry setup to look for any created plans.") from None
    return call


def matches(row, period, amount, name=None):
    item = row.get("item", {})
    ident = row.get("id")
    return (isinstance(ident, str) and ident.startswith("plan_")
            and ident[5:].isalnum() and row.get("period") == period
            and row.get("interval") == 1 and item.get("currency") == "INR"
            and item.get("amount") == amount and (name is None or item.get("name") == name))


def find_or_create(call, existing, period, amount):
    name = f"Wastage Tracker Test {period.title()} INR {amount // 100}"
    if existing:
        if not existing.startswith("plan_") or not existing[5:].isalnum():
            raise SetupError(f"Invalid existing {period} plan ID.")
        row = call("plans/" + existing)
        if row.get("id") != existing or not matches(row, period, amount):
            raise SetupError(f"Existing {period} plan differs from requested price or billing frequency; it was not changed.")
        return row["id"]
    # Look for a matching plan before any creation, including after uncertain responses.
    for offset in range(0, 10000, 100):
        items = call(f"plans?count=100&skip={offset}").get("items")
        if not isinstance(items, list):
            raise SetupError("Unexpected plan list from Razorpay.")
        for row in items:
            if matches(row, period, amount, name):
                return row["id"]
        if len(items) < 100:
            break
    else:
        raise SetupError("Plan search limit reached. No new plan created.")
    row = call("plans", {"period": period, "interval": 1,
                        "item": {"name": name, "amount": amount, "currency": "INR"}})
    if not matches(row, period, amount, name):
        raise SetupError(f"Razorpay did not confirm the expected {period} plan. Check test dashboard.")
    return row["id"]


def write_private(path, values):
    # Preserve comments, credentials and unrelated lines; update only owned settings.
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    output = []
    for line in lines:
        key = line.strip().removeprefix("export ").partition("=")[0].strip()
        if key not in values:
            output.append(line)
    output.extend(f"{key}={value}" for key, value in values.items())
    fd, tmp = tempfile.mkstemp(prefix=".razorpay-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(output) + "\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def setup(path, monthly=99, yearly=999, make_gateway=gateway):
    if not 1 <= monthly <= 100000 or not 1 <= yearly <= 100000:
        raise SetupError("Test prices must be whole rupees between 1 and 100000.")
    config = read_payment_env(path)
    key, secret = config.get("RAZORPAY_KEY_ID", ""), config.get("RAZORPAY_KEY_SECRET", "")
    if not key.startswith("rzp_test_") or not secret:
        raise SetupError("Copy your Razorpay test key file into the backend first. Live keys are refused.")
    for setting in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_MONTHLY_PLAN_ID",
                    "RAZORPAY_YEARLY_PLAN_ID", "RAZORPAY_PLAN_ID", "RAZORPAY_WEBHOOK_SECRET"):
        if setting in os.environ and os.environ[setting] != config.get(setting, ""):
            raise SetupError("Conflicting server environment settings detected. Use one private test configuration.")
    call = make_gateway(key, secret)
    monthly_id = find_or_create(call, config.get("RAZORPAY_MONTHLY_PLAN_ID") or config.get("RAZORPAY_PLAN_ID"),
                                "monthly", monthly * 100)
    write_private(path, {"RAZORPAY_MONTHLY_PLAN_ID": monthly_id})
    print("Monthly test plan confirmed and saved.")
    yearly_id = find_or_create(call, config.get("RAZORPAY_YEARLY_PLAN_ID"), "yearly", yearly * 100)
    write_private(path, {"RAZORPAY_YEARLY_PLAN_ID": yearly_id})
    print("Yearly test plan confirmed and saved.")
    if not config.get("RAZORPAY_WEBHOOK_SECRET"):
        write_private(path, {"RAZORPAY_WEBHOOK_SECRET": secrets.token_urlsafe(32)})
    print("Local webhook secret is ready. Register the HTTPS webhook in the test dashboard separately.")
    print("Restart Django to load the plans. No payments or subscriptions were created.")


def check_only(path, make_gateway=gateway):
    """Read-only provider reachability and configured-plan validation."""
    config = read_payment_env(path)
    key, secret = config.get("RAZORPAY_KEY_ID", ""), config.get("RAZORPAY_KEY_SECRET", "")
    if not key.startswith("rzp_test_") or not secret:
        raise SetupError("Copy valid test-mode credentials into the backend first.")
    call = make_gateway(key, secret)
    response = call("plans?count=1&skip=0")
    if not isinstance(response.get("items"), list):
        raise SetupError("Provider plan-list response could not be verified.")
    print("Test-mode API connection confirmed.")
    complete = True
    for period, setting in (("monthly", "RAZORPAY_MONTHLY_PLAN_ID"), ("yearly", "RAZORPAY_YEARLY_PLAN_ID")):
        ident = config.get(setting) or (config.get("RAZORPAY_PLAN_ID") if period == "monthly" else None)
        if not ident:
            print(f"{period.title()} plan: missing. Run setup-test-payments.bat.")
            complete = False
            continue
        if not ident.startswith("plan_") or not ident[5:].isalnum():
            raise SetupError(f"Invalid {period} plan ID.")
        row = call("plans/" + ident)
        amount = row.get("item", {}).get("amount")
        if type(amount) is not int or amount <= 0 or row.get("id") != ident or not matches(row, period, amount):
            raise SetupError(f"Configured {period} plan did not pass provider validation.")
        print(f"{period.title()} plan verified: INR {amount / 100:.2f}.")
    if not config.get("RAZORPAY_WEBHOOK_SECRET"):
        print("Local webhook secret is missing.")
        complete = False
    else:
        print("Local webhook secret present; remote delivery remains unverified.")
    if not complete:
        raise SetupError("Test payment configuration is incomplete.")
    print("Test plan configuration verified. Checkout and webhook delivery must still be tested.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monthly", type=int, default=99, help="Test monthly price in INR")
    parser.add_argument("--yearly", type=int, default=999, help="Test yearly price in INR")
    parser.add_argument("--check-only", action="store_true", help="Read-only provider and plan verification")
    args = parser.parse_args()
    try:
        if args.check_only:
            check_only(CONFIG)
        else:
            setup(CONFIG, args.monthly, args.yearly)
    except (SetupError, OSError, RuntimeError, ValueError) as exc:
        # Do not print raw HTTP responses, secret data, or arbitrary exceptions.
        print(str(exc) if isinstance(exc, SetupError) else "Could not read or write private test configuration.")
        raise SystemExit(1)
