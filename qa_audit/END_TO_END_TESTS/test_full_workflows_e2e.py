import os
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import SessionLocal
from app.models.models import Employee

client = TestClient(app)


def _login(email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_tc_e01_full_roster_import_and_kpi_oracle():
    """
    End-to-End: Super Admin imports edge_case_roster.csv -> verifies exact row count
    and clean database restoration afterwards.
    """
    sa_headers = _login("superadmin@hryaar.com", "Admin@1234")
    csv_path = os.path.join("qa_audit", "MOCK_DATA", "edge_case_roster.csv")

    with open(csv_path, "rb") as f:
        res = client.post(
            "/api/v1/import/csv?company_id=c-acme-corp-1250",
            headers=sa_headers,
            files={"file": ("edge_case_roster.csv", f, "text/csv")},
        )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data.get("successful_rows", data.get("imported_rows")) == 4

    # Cleanup imported QA mock rows so DB remains spotless
    db = SessionLocal()
    deleted = db.query(Employee).filter(Employee.employee_code.like("QAE-%")).delete(synchronize_session=False)
    db.commit()
    db.close()
    assert deleted == 4
