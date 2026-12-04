import json
import os
import time
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _login(email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_tc_s01_cross_tenant_idor_blocked():
    hr_headers = _login("hr@acme.com", "Acme@1234")
    res = client.get("/api/v1/dashboard/kpis?company_id=c-synergia-bio-450", headers=hr_headers)
    assert res.status_code == 403


def test_tc_s02_partner_cannot_add_users():
    partner_headers = _login("partner@talentpro.com", "Partner@1234")
    res = client.post(
        "/api/v1/partner/clients/c-acme-corp-1250/users",
        headers=partner_headers,
        json={"full_name": "Blocked User", "email": "blocked@acme.com", "password": "Password@1234"},
    )
    assert res.status_code == 403


def test_tc_s03_svg_stored_xss_rejected():
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    malicious_svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    res = client.post(
        "/api/v1/company/branding/logo",
        headers=sa_headers,
        files={"file": ("evil.svg", malicious_svg, "image/svg+xml")},
    )
    assert res.status_code == 400
    assert "Unsafe SVG" in res.json()["detail"]


def test_tc_s04_forbidden_file_extension_rejected():
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    res = client.post(
        "/api/v1/import/csv?company_id=c-acme-corp-1250",
        headers=sa_headers,
        files={"file": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert res.status_code == 400


def test_tc_s05_oversized_csv_upload_rejected():
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    oversized = b"a" * (10 * 1024 * 1024 + 1024)
    res = client.post(
        "/api/v1/import/csv?company_id=c-acme-corp-1250",
        headers=sa_headers,
        files={"file": ("huge.csv", oversized, "text/csv")},
    )
    assert res.status_code == 413


def test_tc_s06_sqli_payloads_safe_in_employee_search():
    hr_headers = _login("hr@acme.com", "Acme@1234")
    with open(os.path.join("qa_audit", "MOCK_DATA", "boundary_vectors.json")) as f:
        payloads = json.load(f)["sqli_payloads"]

    for sqli in payloads:
        res = client.get("/api/v1/employees", headers=hr_headers, params={"search": sqli})
        assert res.status_code == 200
        assert isinstance(res.json(), list)


def test_tc_s07_stripe_webhook_replay_rejected():
    stale_ts = int(time.time()) - 600  # 10 minutes old (> 5-min window)
    res = client.post(
        "/api/v1/billing/webhooks/stripe",
        headers={"Stripe-Signature": f"t={stale_ts},v1=deadbeef"},
        content=b'{"type":"checkout.session.completed"}',
    )
    assert res.status_code in (400, 503)


def test_tc_s08_owasp_security_headers_present():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_tc_s09_dpdp_right_to_access_and_no_store_headers():
    hr_headers = _login("hr@acme.com", "Acme@1234")
    res = client.get("/api/v1/company/dpdp/export-my-data", headers=hr_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["dpdp_act_reference"] == "Section 11 - Right to Access Personal Data"
    assert data["user_account"]["email"] == "hr@acme.com"
    assert "no-store" in (res.headers.get("Cache-Control") or "")

