# DPDP Act 2023 — Technical Security & Privacy Compliance Matrix

**Platform**: HRYAAR Digi-PoSH Multi-Tenant SaaS  
**Applicable Law**: Digital Personal Data Protection Act, 2023 (India) & PoSH Act, 2013

## 1. Reasonable Security Safeguards — Section 8(5)
- **Strict Multi-Tenant Isolation**: Every database query is scoped to `company_id` via `get_tenant_company_id(...)` (deny-by-default RBAC). Cross-tenant IDOR attempts return `HTTP 403 Forbidden`.
- **Cryptographic Password Storage**: 12-round salted `bcrypt` hashing + constant-time `hmac.compare_digest` verification + enforced password complexity (8+ chars, upper, lower, digit, special).
- **Authorized-Only Access & Instant Session Revocation**: `AUTO_PROVISION_GOOGLE_USERS=False`, JWT JTI tracking in `UserSession`, and instant cluster-wide session revocation on logout, password reset, role change, or suspension.
- **Private Storage for PII Uploads**: Uploaded employee CSV/Excel rosters are stored in a private non-public directory (`backend/app/private_uploads/`), never exposed in public `/static/uploads/`.
- **Data Minimization on Public Endpoints**: Public certificate verification (`GET /api/v1/training/certificate/{id}`) masks personal email addresses (`a***@domain.com`).
- **No-Cache PII Headers & OWASP Hardening**: `Cache-Control: no-store, no-cache, must-revalidate, private`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Strict-Transport-Security`, and `Referrer-Policy`.
- **Abuse & Injection Defenses**: Multi-tier distributed rate limiters (Auth 30/min, Billing 30/min, Sensitive 15/min, General API 240/min), SQLAlchemy parameterized queries, SVG Stored XSS rejection, and 10 MB upload ceiling.

## 2. Data Principal Rights — Sections 11 & 12
- **Right to Access (`GET /api/v1/company/dpdp/export-my-data`)**: Any authenticated user can export all personal data stored about them in structured JSON, logged in `AuditLog` (`DPDP_DATA_EXPORT`).
- **Right to Erasure (`DELETE /api/v1/company/dpdp/erasure/{employee_id}`)**: Irreversibly anonymizes employee PII (`Redacted User`, `erased_<id>@redacted.local`, `status="ERASED"`) while retaining anonymized aggregate PoSH compliance counts as required under the PoSH Act 2013, logged in `AuditLog` (`DPDP_DATA_ERASURE`).

## 3. Webhook & Third-Party Data Transfer Security
- **n8n Mail-to-List**: Webhook URL is strictly server-side (`N8N_MAIL_WEBHOOK_URL`), never exposed in frontend code, and only transmits `ACTIVE` employees' name and email for the authenticated company.
- **Payment Webhooks**: HMAC-SHA256 signature verification, 5-minute Stripe replay window, and strict amount matching before fulfillment.
