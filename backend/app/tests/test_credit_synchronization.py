import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import SessionLocal
from app.models.models import Company, Employee, ClientServiceRequest, AuditLog

client = TestClient(app)


def _login(email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _create_isolated_company(quota: int) -> str:
    db = SessionLocal()
    cid = f"c-credit-test-{uuid.uuid4().hex[:8]}"
    db.add(Company(
        id=cid,
        name=f"Credit Test Org {cid[-4:]}",
        slug=cid,
        company_type="CLIENT",
        assigned_seat_quota=quota,
        is_active=True,
        status="ACTIVE",
    ))
    db.commit()
    db.close()
    return cid


def _cleanup_company(cid: str):
    db = SessionLocal()
    db.query(AuditLog).filter(AuditLog.company_id == cid).delete()
    db.query(ClientServiceRequest).filter(ClientServiceRequest.company_id == cid).delete()
    db.query(Employee).filter(Employee.company_id == cid).delete()
    db.query(Company).filter(Company.id == cid).delete()
    db.commit()
    db.close()


def _create_emp_request(cid: str, employees: list) -> str:
    db = SessionLocal()
    req = ClientServiceRequest(
        company_id=cid,
        request_type="EMPLOYEE_ADD_REQUEST",
        title=f"Add {len(employees)} Employee(s)",
        description="Credit sync test request",
        category="ENROLLMENT",
        priority="NORMAL",
        row_count=len(employees),
        status="PENDING",
        payload_json=json.dumps({"employees": employees}),
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    rid = req.id
    db.close()
    return rid


def test_1_to_8_and_11_full_credit_synchronization_lifecycle():
    """
    Verifies:
    1. Pending employees do NOT consume credits.
    2. Rejected employees do NOT consume credits.
    3. Approving 1 employee deducts 1 credit.
    4. Re-approving / existing employee is NOT charged twice.
    5. Approving 5 employees deducts 5 credits.
    6. Approval FAILS (HTTP 400) when credits are insufficient; request stays PENDING.
    7. Additional credit allocation updates balance correctly.
    8. Previously pending employees can be approved after allocation.
    11. Client (/company/credits) and Super Admin (/super-admin/companies) show matching balances.
    """
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    cid = _create_isolated_company(quota=6)

    try:
        # Pending request does NOT consume credits
        req1_id = _create_emp_request(cid, [{"name": "Emp One", "email": f"emp1.{cid}@test.local"}])
        cred = client.get(f"/api/v1/company/credits?company_id={cid}", headers=sa_headers).json()
        assert cred["credits_total"] == 6
        assert cred["credits_used"] == 0
        assert cred["credits_remaining"] == 6

        # Rejected request does NOT consume credits
        req_rej_id = _create_emp_request(cid, [{"name": "Emp Reject", "email": f"rej.{cid}@test.local"}])
        rej_res = client.patch(
            f"/api/v1/super-admin/service-requests/{req_rej_id}",
            headers=sa_headers,
            json={"status": "REJECTED", "admin_notes": "Not eligible"},
        )
        assert rej_res.status_code == 200
        assert rej_res.json()["credits_deducted"] == 0
        assert rej_res.json()["credits_remaining"] == 6

        # Approve 1 employee -> deducts exactly 1 credit (remaining = 5)
        app1 = client.patch(
            f"/api/v1/super-admin/service-requests/{req1_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert app1.status_code == 200
        assert app1.json()["credits_deducted"] == 1
        assert app1.json()["credits_used"] == 1
        assert app1.json()["credits_remaining"] == 5

        # Re-approving same request -> idempotent (0 additional credits deducted)
        app1_dup = client.patch(
            f"/api/v1/super-admin/service-requests/{req1_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert app1_dup.status_code == 200
        assert app1_dup.json()["credits_deducted"] == 0
        assert app1_dup.json()["credits_remaining"] == 5

        # Approving 5 new employees -> deducts 5 credits (remaining = 0)
        five_emps = [{"name": f"Batch {i}", "email": f"b{i}.{cid}@test.local"} for i in range(5)]
        req5_id = _create_emp_request(cid, five_emps)
        app5 = client.patch(
            f"/api/v1/super-admin/service-requests/{req5_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert app5.status_code == 200
        assert app5.json()["credits_deducted"] == 5
        assert app5.json()["credits_used"] == 6
        assert app5.json()["credits_remaining"] == 0

        # Insufficient credits: approving 2 more employees MUST fail (400) & stay PENDING
        two_more = [{"name": f"Extra {i}", "email": f"ex{i}.{cid}@test.local"} for i in range(2)]
        req_over_id = _create_emp_request(cid, two_more)
        fail_res = client.patch(
            f"/api/v1/super-admin/service-requests/{req_over_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert fail_res.status_code == 400
        assert "Insufficient credits" in fail_res.json()["detail"]

        db = SessionLocal()
        still_pending = db.query(ClientServiceRequest).filter(ClientServiceRequest.id == req_over_id).first()
        assert still_pending.status == "PENDING"
        db.close()

        # Allocate +4 additional credits via CREDIT_APPROVAL_REQUEST
        db = SessionLocal()
        cred_req = ClientServiceRequest(
            company_id=cid,
            request_type="CREDIT_APPROVAL_REQUEST",
            title="Add +4 Credits",
            description="Need 4 more seats",
            row_count=4,
            status="PENDING",
        )
        db.add(cred_req)
        db.commit()
        db.refresh(cred_req)
        cred_req_id = cred_req.id
        db.close()

        grant_res = client.patch(
            f"/api/v1/super-admin/service-requests/{cred_req_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert grant_res.status_code == 200
        assert grant_res.json()["credits_granted"] == 4
        assert grant_res.json()["credits_total"] == 10
        assert grant_res.json()["credits_remaining"] == 4

        # Now previously pending 2-employee request CAN be approved (remaining -> 2)
        ok_after_grant = client.patch(
            f"/api/v1/super-admin/service-requests/{req_over_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert ok_after_grant.status_code == 200
        assert ok_after_grant.json()["credits_deducted"] == 2
        assert ok_after_grant.json()["credits_used"] == 8
        assert ok_after_grant.json()["credits_remaining"] == 2

        # Verify Client Credits API and Super Admin Companies API report identical balances
        client_view = client.get(f"/api/v1/company/credits?company_id={cid}", headers=sa_headers).json()
        sa_comps = client.get("/api/v1/super-admin/companies", headers=sa_headers).json()
        sa_comp = next(c for c in sa_comps if c["id"] == cid)
        assert client_view["credits_total"] == sa_comp["assigned_seat_quota"] == 10
        assert client_view["credits_used"] == sa_comp["total_employees"] == 8
        assert client_view["credits_remaining"] == 2
    finally:
        _cleanup_company(cid)


def test_9_10_concurrent_approvals_cannot_overspend_credits():
    """Two simultaneous approvals competing for 1 last credit: at most 1 succeeds, never negative."""
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    cid = _create_isolated_company(quota=1)

    try:
        r1 = _create_emp_request(cid, [{"name": "Race A", "email": f"racea.{cid}@test.local"}])
        r2 = _create_emp_request(cid, [{"name": "Race B", "email": f"raceb.{cid}@test.local"}])

        def approve(rid):
            return client.patch(
                f"/api/v1/super-admin/service-requests/{rid}",
                headers=sa_headers,
                json={"status": "APPROVED"},
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as ex:
            codes = list(ex.map(approve, [r1, r2]))

        assert codes.count(200) == 1
        assert codes.count(400) == 1

        cred = client.get(f"/api/v1/company/credits?company_id={cid}", headers=sa_headers).json()
        assert cred["credits_used"] == 1
        assert cred["credits_remaining"] == 0
    finally:
        _cleanup_company(cid)


def test_12_client_csv_upload_then_superadmin_approve_adds_employees_and_subtracts_credits():
    """
    End-to-End: Client uploads CSV with 3 new employees -> credits remain untouched while PENDING ->
    Super Admin approves -> all 3 employees are inserted into DB at 0% progress (ACTIVE),
    credits_used increases by +3 and credits_remaining decreases by -3 on BOTH Client and Super Admin!
    """
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    cid = _create_isolated_company(quota=10)
    try:
        csv_bytes = (
            "name,email,department,designation\n"
            f"New One,new1.{cid}@test.local,Engineering,Dev\n"
            f"New Two,new2.{cid}@test.local,HR,Executive\n"
            f"New Three,new3.{cid}@test.local,Sales,Lead\n"
        ).encode("utf-8")

        up = client.post(
            "/api/v1/company/service-requests/upload-csv",
            headers=sa_headers,
            data={"company_id": cid, "notes": "3 new employees"},
            files={"file": ("three_new.csv", csv_bytes, "text/csv")},
        )
        assert up.status_code == 200, up.text
        req_id = up.json()["request_id"]

        # Before approval: 0 used, 10 remaining
        c_before = client.get(f"/api/v1/company/credits?company_id={cid}", headers=sa_headers).json()
        assert c_before["credits_used"] == 0
        assert c_before["credits_remaining"] == 10

        # Super Admin approves CSV roster request (even without auto_ingest flag!)
        app_res = client.patch(
            f"/api/v1/super-admin/service-requests/{req_id}",
            headers=sa_headers,
            json={"status": "APPROVED"},
        )
        assert app_res.status_code == 200, app_res.text
        assert app_res.json()["credits_deducted"] == 3
        assert app_res.json()["credits_used"] == 3
        assert app_res.json()["credits_remaining"] == 7

        # Verify all 3 employees exist in DB at 0% progress & ACTIVE
        db = SessionLocal()
        emps = db.query(Employee).filter(Employee.company_id == cid).all()
        db.close()
        assert len(emps) == 3
        assert all(e.status == "ACTIVE" and (e.training_progress_pct or 0.0) == 0.0 for e in emps)

        # Verify Client & Super Admin dashboards report identical balances (3 used, 7 remaining)
        c_after = client.get(f"/api/v1/company/credits?company_id={cid}", headers=sa_headers).json()
        assert c_after["credits_used"] == 3
        assert c_after["credits_remaining"] == 7
        sa_comp = next(c for c in client.get("/api/v1/super-admin/companies", headers=sa_headers).json() if c["id"] == cid)
        assert sa_comp["total_employees"] == 3
        assert sa_comp["assigned_seat_quota"] == 10
    finally:
        _cleanup_company(cid)

