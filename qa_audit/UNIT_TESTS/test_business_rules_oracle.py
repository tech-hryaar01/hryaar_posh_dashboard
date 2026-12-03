import os
import json
from datetime import datetime, timezone, timedelta
import pytest

from app.core.security import validate_password_strength, get_password_hash, verify_password
from app.api.v1.billing import calculate_seat_pricing
from app.api.v1.endpoints import _dispatch_n8n_mail_webhook
from app.schemas.schemas import serialize_utc_dt


# Independent mathematical reference oracle (NOT calling app implementation)
def independent_seat_price_oracle(seats: int, currency: str) -> int:
    if seats <= 0:
        return 0
    if currency == "INR":
        rate = 19900 if seats <= 19 else (14900 if seats <= 99 else 9900)
        return seats * rate
    rate = 250 if seats <= 19 else (180 if seats <= 99 else 120)
    return seats * rate


def test_tc_u01_u02_password_policy_and_bcrypt_roundtrip():
    assert validate_password_strength("Admin@2026!") is None
    assert validate_password_strength("Str0ng#Pass99") is None

    # Weak / boundary cases
    assert validate_password_strength("") is not None
    assert validate_password_strength("Ab1!xyz") is not None       # 7 chars (1 below min 8)
    assert validate_password_strength("alllower1!") is not None    # no uppercase
    assert validate_password_strength("ALLUPPER1!") is not None    # no lowercase
    assert validate_password_strength("NoDigits!!") is not None    # no digit
    assert validate_password_strength("NoSpecial12") is not None   # no special char

    hashed = get_password_hash("Admin@2026!")
    assert hashed.startswith("$2")
    assert verify_password("Admin@2026!", hashed) is True
    assert verify_password("Wrong@2026!", hashed) is False


@pytest.mark.parametrize("seats", [-5, 0, 1, 19, 20, 99, 100, 500])
def test_tc_u03_u04_seat_pricing_independent_oracle(seats):
    for currency in ("INR", "USD"):
        expected = independent_seat_price_oracle(seats, currency)
        actual = calculate_seat_pricing(seats, currency)
        assert actual == expected, f"Mismatch for {seats} {currency}: actual={actual}, expected={expected}"


def test_tc_u05_utc_iso8601_serialization_oracle():
    assert serialize_utc_dt(None) is None

    naive = datetime(2026, 12, 3, 15, 30, 0)
    assert serialize_utc_dt(naive) == "2026-12-03T15:30:00Z"

    # IST (+05:30) 21:00:00 must convert to 15:30:00Z
    ist = timezone(timedelta(hours=5, minutes=30))
    aware_ist = datetime(2026, 12, 3, 21, 0, 0, tzinfo=ist)
    assert serialize_utc_dt(aware_ist) == "2026-12-03T15:30:00Z"


def test_tc_u06_n8n_webhook_url_scheme_validation():
    res_empty = _dispatch_n8n_mail_webhook("", {"event": "TEST"})
    assert res_empty["n8n_dispatched"] is False
    assert res_empty["n8n_status"] == "NOT_CONFIGURED"

    for bad_url in ("file:///etc/passwd", "ftp://internal.local/hook", "javascript:alert(1)"):
        res = _dispatch_n8n_mail_webhook(bad_url, {"event": "TEST"})
        assert res["n8n_dispatched"] is False
        assert res["n8n_status"] == "INVALID_URL_SCHEME"
