import json
import os
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import SessionLocal
from app.models.models import Company, ClientServiceRequest

client = TestClient(app)


def _login(email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_tc_i01_credit_request_boundary_validation():
    headers = _login("hr@acme.com", "Acme@1234")
    with open(os.path.join("qa_audit", "MOCK_DATA", "boundary_vectors.json")) as f:
        vectors = json.load(f)["credit_request_invalid"]

    for payload in vectors:
        r = client.post("/api/v1/company/credits/request", headers=headers, json=payload)
        assert r.status_code == 400, f"Expected 400 for {payload}, got {r.status_code}: {r.text}"


def test_tc_i02_i03_i04_credit_approval_lifecycle_and_idempotency():
    hr_headers = _login("hr@acme.com", "Acme@1234")
    partner_headers = _login("partner@talentpro.com", "Partner@1234")
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")

    db = SessionLocal()
    comp_before = db.query(Company).filter(Company.id == "c-acme-corp-1250").first()
    initial_quota = comp_before.assigned_seat_quota or 0
    db.close()

    # 1. Client submits credit request notice
    req_res = client.post(
        "/api/v1/company/credits/request",
        headers=hr_headers,
        json={"requested_credits": 25, "message": "QA Audit: Need 25 additional user credits for new hires."},
    )
    assert req_res.status_code == 200, req_res.text
    req_id = req_res.json()["request_id"]

    try:
        # 2. Partner sees the client's request in GET /partner/service-requests
        p_reqs = client.get("/api/v1/partner/service-requests", headers=partner_headers)
        assert p_reqs.status_code == 200
        ids = [r["id"] for r in p_reqs.json()]
        assert req_id in ids, "Partner did not receive client's credit request!"

        # 3. Super Admin approves request -> quota increases by +25
        app1 = client.patch(
            f"/api/v1/super-admin/service-requests/{req_id}",
            headers=sa_headers,
            json={"status": "APPROVED", "admin_notes": "Approved in QA audit"},
        )
        assert app1.status_code == 200
        assert app1.json()["credits_granted"] == 25

        # 4. Duplicate approval MUST be idempotent (0 additional credits granted)
        app2 = client.patch(
            f"/api/v1/super-admin/service-requests/{req_id}",
            headers=sa_headers,
            json={"status": "APPROVED", "admin_notes": "Duplicate approval attempt"},
        )
        assert app2.status_code == 200
        assert app2.json()["credits_granted"] == 0

        db = SessionLocal()
        comp_after = db.query(Company).filter(Company.id == "c-acme-corp-1250").first()
        assert comp_after.assigned_seat_quota == initial_quota + 25
        # Restore original quota & clean up test request
        comp_after.assigned_seat_quota = initial_quota
        db.query(ClientServiceRequest).filter(ClientServiceRequest.id == req_id).delete()
        db.commit()
        db.close()
    except Exception:
        db = SessionLocal()
        comp_fix = db.query(Company).filter(Company.id == "c-acme-corp-1250").first()
        if comp_fix:
            comp_fix.assigned_seat_quota = initial_quota
        db.query(ClientServiceRequest).filter(ClientServiceRequest.id == req_id).delete()
        db.commit()
        db.close()
        raise


def test_tc_i05_webinar_mail_and_reminders_n8n_response_contract():
    hr_headers = _login("hr@acme.com", "Acme@1234")
    w_res = client.get("/api/v1/dashboard/webinars", headers=hr_headers)
    assert w_res.status_code == 200
    webinars = w_res.json()
    assert len(webinars) >= 1
    wid = webinars[0]["id"]

    # Trigger Mail-to-List with empty n8n URL -> graceful NOT_CONFIGURED
    m_res = client.post(f"/api/v1/dashboard/webinars/{wid}/mail-all", headers=hr_headers, json={})
    assert m_res.status_code == 200
    assert m_res.json()["n8n"]["n8n_status"] == "NOT_CONFIGURED"

    # Trigger 7-day reminder with client-supplied URL -> ignored (server-managed N8N_MAIL_WEBHOOK_URL only, zero SSRF)
    r_res = client.post(
        f"/api/v1/dashboard/webinars/{wid}/trigger-reminders",
        headers=hr_headers,
        json={"reminder_type": "7_DAYS", "n8n_webhook_url": "ftp://invalid.hook"},
    )
    assert r_res.status_code == 200
    assert r_res.json()["n8n"]["n8n_status"] != "INVALID_URL_SCHEME"


def test_tc_i06_billing_checkout_input_validation():
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    bad_seats = client.post(
        "/api/v1/billing/checkout",
        headers=sa_headers,
        json={"company_id": "c-acme-corp-1250", "seats_to_add": "not-a-number"},
    )
    assert bad_seats.status_code == 400
