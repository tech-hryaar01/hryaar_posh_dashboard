# Master Test Plan — HRYAAR Digi-PoSH Multi-Tenant SaaS

## 1. Objectives
Validate correctness, multi-tenant isolation, payment/credit integrity, abuse prevention, n8n Mail-to-List integration, and performance stability across all layers using **independent expected-result oracles** and **reproducible seeded mock datasets**.

## 2. Test Pyramid & Scope
1. **Unit Tests (`qa_audit/UNIT_TESTS/`)**: Pure business logic with independent mathematical & formatting oracles (tiered pricing boundaries 0/1/19/20/99/100/1000, password policy, UTC ISO-8601 `Z` serialization, n8n URL scheme guard).
2. **Integration Tests (`qa_audit/INTEGRATION_TESTS/`)**: FastAPI + SQLAlchemy DB integration for Credit Approval Request (`POST /company/credits/request`), Idempotent Super Admin Approval (`PATCH /super-admin/service-requests/{id}`), Partner Client Request visibility (`GET /partner/service-requests`), n8n Webinar & Reminder webhook triggers, and CSV/Excel multi-alias ingestion.
3. **End-to-End Tests (`qa_audit/END_TO_END_TESTS/`)**: Full multi-role business workflows (Client requests credits -> Partner sees request -> Super Admin approves -> Quota increases -> Employee roster imported -> Certificate verified).
4. **Security Tests (`qa_audit/SECURITY_TESTS/`)**: Cross-tenant IDOR, Partner read-only user enforcement (`403`), SQL injection payloads, SVG Stored XSS rejection, 10 MB upload ceiling (`413`), forbidden file extensions (`400`), Stripe webhook replay (`>300s`) & amount mismatch, OWASP headers.
5. **Performance & Concurrency Tests (`qa_audit/PERFORMANCE_TESTS/`)**: Parallel health/dashboard requests, latency P95 SLA checks, and concurrent credit approval idempotency.
6. **Frontend Static & Type Safety**: `npx tsc --noEmit` across all Next.js TypeScript components including English/Marathi `i18n.tsx`.

## 3. Entry & Exit Criteria
- **Entry**: Clean database migrations (`run_migrations()`), seeded demo fixtures, reproducible mock data in `qa_audit/MOCK_DATA/`.
- **Exit**: 100% of test suites executed (existing 40 backend tests + all new `qa_audit/` suites + frontend TypeScript check), zero silent skips, all defects fixed or formally logged in `BUG_REPORT.md`.
