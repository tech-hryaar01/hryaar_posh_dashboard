import base64
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.models import AuditLog, Company, Employee, Webinar
from app.services.gmail_service import (
    GmailService,
    GmailConfigError,
    GmailAuthError,
    GmailServiceError,
    GOOGLE_TOKEN_URL,
    GMAIL_SEND_URL,
    build_raw_mime_message,
)

client = TestClient(app)


def _mock_response(status_code: int, json_data: dict):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data
    return resp


def _login(email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _configure_fake_gmail(monkeypatch):
    monkeypatch.setattr(settings, "GMAIL_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(settings, "GMAIL_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(settings, "GMAIL_REFRESH_TOKEN", "test-refresh-token")
    monkeypatch.setattr(settings, "GMAIL_SENDER", "compliance@hryaar.test")


@pytest.mark.asyncio
async def test_1_successful_oauth_token_refresh(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.post.return_value = _mock_response(200, {"access_token": "fresh-token-123"})

    token = await svc.get_access_token(mock_client)
    assert token == "fresh-token-123"
    mock_client.post.assert_called_once()
    assert mock_client.post.call_args[0][0] == GOOGLE_TOKEN_URL


@pytest.mark.asyncio
async def test_2_successful_gmail_email_delivery(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()

    async def fake_post(url, **kwargs):
        if url == GOOGLE_TOKEN_URL:
            return _mock_response(200, {"access_token": "tok-ok"})
        assert url == GMAIL_SEND_URL
        raw = kwargs["json"]["raw"]
        decoded = base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8")
        assert "To: alice@company.test" in decoded
        assert "From: compliance@hryaar.test" in decoded
        return _mock_response(200, {"id": "msg-1"})

    with patch("httpx.AsyncClient.post", side_effect=fake_post):
        res = await svc.send_bulk_emails(
            recipients=[{"email": "alice@company.test", "name": "Alice"}],
            subject="Webinar Invite",
            body_builder=lambda r: f"Hi {r['name']}",
        )
    assert res["sent_count"] == 1
    assert res["failed_count"] == 0
    assert res["skipped_count"] == 0


@pytest.mark.asyncio
async def test_3_missing_gmail_env_vars(monkeypatch):
    monkeypatch.setattr(settings, "GMAIL_CLIENT_ID", None)
    monkeypatch.setattr(settings, "GMAIL_CLIENT_SECRET", None)
    monkeypatch.setattr(settings, "GMAIL_REFRESH_TOKEN", None)
    monkeypatch.setattr(settings, "GMAIL_SENDER", None)
    svc = GmailService()
    with pytest.raises(GmailConfigError):
        await svc.send_bulk_emails(
            recipients=[{"email": "alice@company.test", "name": "Alice"}],
            subject="Test",
            body_builder=lambda r: "Body",
        )


@pytest.mark.asyncio
async def test_4_invalid_refresh_token(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()
    with patch("httpx.AsyncClient.post", return_value=_mock_response(400, {"error": "invalid_grant"})):
        with pytest.raises(GmailAuthError):
            await svc.send_bulk_emails(
                recipients=[{"email": "alice@company.test", "name": "Alice"}],
                subject="Test",
                body_builder=lambda r: "Body",
            )


@pytest.mark.asyncio
async def test_5_gmail_api_auth_failure(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()

    async def fake_post(url, **kwargs):
        if url == GOOGLE_TOKEN_URL:
            return _mock_response(200, {"access_token": "tok"})
        return _mock_response(401, {"error": "unauthorized"})

    with patch("httpx.AsyncClient.post", side_effect=fake_post):
        res = await svc.send_bulk_emails(
            recipients=[{"email": "alice@company.test", "name": "Alice"}],
            subject="Test",
            body_builder=lambda r: "Body",
        )
    assert res["sent_count"] == 0
    assert res["failed_count"] == 1
    assert any("401" in e for e in res["errors"])


@pytest.mark.asyncio
async def test_6_gmail_api_quota_rate_limit(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()

    async def fake_post(url, **kwargs):
        if url == GOOGLE_TOKEN_URL:
            return _mock_response(200, {"access_token": "tok"})
        return _mock_response(429, {"error": "rateLimitExceeded"})

    with patch("httpx.AsyncClient.post", side_effect=fake_post):
        res = await svc.send_bulk_emails(
            recipients=[{"email": "alice@company.test", "name": "Alice"}],
            subject="Test",
            body_builder=lambda r: "Body",
        )
    assert res["sent_count"] == 0
    assert res["failed_count"] == 1
    assert any("429" in e for e in res["errors"])


@pytest.mark.asyncio
async def test_7_network_timeout(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()

    async def fake_post(url, **kwargs):
        if url == GOOGLE_TOKEN_URL:
            return _mock_response(200, {"access_token": "tok"})
        raise httpx.TimeoutException("connect timeout")

    with patch("httpx.AsyncClient.post", side_effect=fake_post):
        res = await svc.send_bulk_emails(
            recipients=[{"email": "alice@company.test", "name": "Alice"}],
            subject="Test",
            body_builder=lambda r: "Body",
        )
    assert res["sent_count"] == 0
    assert res["failed_count"] == 1
    assert any("timed out" in e.lower() for e in res["errors"])


@pytest.mark.asyncio
async def test_8_one_successful_and_one_failed_recipient(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService(max_concurrency=1)
    call_num = {"n": 0}

    async def fake_post(url, **kwargs):
        if url == GOOGLE_TOKEN_URL:
            return _mock_response(200, {"access_token": "tok"})
        call_num["n"] += 1
        return _mock_response(200, {"id": "ok"}) if call_num["n"] == 1 else _mock_response(500, {"error": "backendError"})

    with patch("httpx.AsyncClient.post", side_effect=fake_post):
        res = await svc.send_bulk_emails(
            recipients=[
                {"email": "ok@company.test", "name": "Ok User"},
                {"email": "fail@company.test", "name": "Fail User"},
            ],
            subject="Test",
            body_builder=lambda r: "Body",
        )
    assert res["sent_count"] == 1
    assert res["failed_count"] == 1


@pytest.mark.asyncio
async def test_9_empty_and_invalid_employee_email_list(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    svc = GmailService()
    res = await svc.send_bulk_emails(
        recipients=[{"email": "", "name": "Empty"}, {"email": "not-an-email", "name": "Bad"}],
        subject="Test",
        body_builder=lambda r: "Body",
    )
    assert res["sent_count"] == 0
    assert res["failed_count"] == 0
    assert res["skipped_count"] == 2


def test_10_11_12_endpoint_tenant_isolation_counters_and_audit_logging(monkeypatch):
    _configure_fake_gmail(monkeypatch)
    hr_headers = _login("hr@acme.com", "Acme@1234")
    w_res = client.get("/api/v1/dashboard/webinars", headers=hr_headers)
    assert w_res.status_code == 200
    wid = w_res.json()[0]["id"]

    db = SessionLocal()
    webinar_before = db.query(Webinar).filter(Webinar.id == wid).first()
    prev_dispatched = webinar_before.total_emails_dispatched or 0
    db.close()

    mock_result = {"sent_count": 3, "failed_count": 1, "skipped_count": 0, "total_candidates": 4, "errors": ["HTTP 500"]}
    with patch("app.api.v1.endpoints.gmail_service.send_bulk_emails", new=AsyncMock(return_value=mock_result)) as mock_send:
        res = client.post(f"/api/v1/dashboard/webinars/{wid}/mail-all", headers=hr_headers, json={})
        assert res.status_code == 200
        body = res.json()
        assert body["sent_count"] == 3
        assert body["failed_count"] == 1
        assert "recipient_emails" not in body  # Never expose employee emails in response

        # Verify cross-company isolation: every recipient passed to gmail_service belongs to Acme
        sent_recipients = mock_send.call_args.kwargs["recipients"]
        db = SessionLocal()
        acme_emails = {
            e.email.strip()
            for e in db.query(Employee).filter(Employee.company_id == "c-acme-corp-1250", Employee.status == "ACTIVE").all()
            if e.email
        }
        assert all(r["email"] in acme_emails for r in sent_recipients)

        # Verify dispatch counter updated ONLY by sent_count (3, not 4)
        webinar_after = db.query(Webinar).filter(Webinar.id == wid).first()
        assert webinar_after.total_emails_dispatched == prev_dispatched + 3

        # Verify accurate audit log recorded
        audit = (
            db.query(AuditLog)
            .filter(AuditLog.company_id == "c-acme-corp-1250", AuditLog.action == "WEBINAR_MAIL_ALL_SENT")
            .order_by(AuditLog.created_at.desc())
            .first()
        )
        assert audit is not None
        assert "sent=3, failed=1" in audit.details
        db.close()

    # Invalid reminder_type rejected with HTTP 400
    bad_rem = client.post(
        f"/api/v1/dashboard/webinars/{wid}/trigger-reminders",
        headers=hr_headers,
        json={"reminder_type": "30_DAYS"},
    )
    assert bad_rem.status_code == 400
