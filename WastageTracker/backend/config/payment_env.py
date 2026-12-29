"""Read a private, server-only Razorpay configuration without executing it."""
from pathlib import Path
from typing import Mapping

PAYMENT_KEYS = frozenset({
    "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_PLAN_ID",
    "RAZORPAY_MONTHLY_PLAN_ID", "RAZORPAY_YEARLY_PLAN_ID",
    "RAZORPAY_TOTAL_COUNT", "RAZORPAY_YEARLY_TOTAL_COUNT",
    "RAZORPAY_WEBHOOK_SECRET",
})


def read_payment_env(path: Path) -> dict[str, str]:
    """Accept plain NAME=value assignments and matching quotes, with no expansion."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError):
        raise RuntimeError("Cannot read private Razorpay configuration.") from None
    values = {}
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.removeprefix("export ").partition("=")
        key = key.strip()
        if key not in PAYMENT_KEYS:
            continue
        value = value.strip()
        if not sep or key in values or (
            value.startswith(("'", '"')) and (len(value) < 2 or value[-1] != value[0])
        ):
            raise ValueError(f"Invalid or duplicate Razorpay setting on line {number}.")
        if value.startswith(("'", '"')):
            value = value[1:-1]
        values[key] = value
    return values


def payment_value(key: str, environment: Mapping[str, str],
                  private_values: Mapping[str, str], default: str = "") -> str:
    """Explicit deployment environment variables always take precedence."""
    return environment.get(key, private_values.get(key, default))
