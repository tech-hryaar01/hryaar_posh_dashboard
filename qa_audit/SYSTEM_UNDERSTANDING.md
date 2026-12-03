# System Understanding & Architecture Map

## 1. Application Overview
**HRYAAR Digi-PoSH Multi-Tenant SaaS** is a 3-tier statutory PoSH (Prevention of Sexual Harassment of Women at Workplace Act, 2013) compliance, training, assessment, and governance platform.

- **Backend**: FastAPI (`Python 3.10+`), SQLAlchemy 2.0 ORM, Pydantic v2, PostgreSQL (production/Neon) + SQLite (local/test), Distributed Cache (`ClusterKVStore` / Redis), ReportLab PDF generation, Pandas + OpenPyXL CSV/Excel ingestion.
- **Frontend**: Next.js 16 (App Router, TypeScript, Tailwind CSS), Axios API client with automatic retry & proxy gateway (`/api/v1/[...path]`), Server-Sent Events (SSE) realtime notifications, English (`en`) & Marathi (`mr`) i18n (`LanguageProvider`).
- **Deployment**: Vercel (Frontend) -> Render Web Service (`https://hryaar-posh-dashboard-xpd1.onrender.com`, Backend) -> Neon PostgreSQL.

## 2. Multi-Tenant Role Hierarchy
1. **Super Admin (`SUPER_ADMIN` / `PLATFORM_ADMIN`)**: Global platform governance, tenant creation, user CRUD & session revocation, Leap10x CSV/Excel ingestion, credit approval (`CREDIT_APPROVAL_REQUEST`), system health & audit logs.
2. **Partner (`PARTNER_ADMIN` / `MIDDLEMAN_ADMIN` / `PARTNER_*`)**: Manages assigned client organisations (`Company.partner_id == partner.id`), branding customization, read-only visibility into client users (strictly blocked from adding users via `403`), and visibility into client credit/user requests (`GET /api/v1/partner/service-requests`). Billing/top-up UI removed for partners.
3. **Client HR Admin (`COMPANY_ADMIN` / `HR_ADMIN` / `HR_MANAGER`)**: Strictly locked to own `company_id`. Views Dashboard Pulse KPIs, Employee Audit Roster, side-by-side Live Webinars + Automated Reminders (each with n8n Mail-to-List webhook integration), Employee Credits & Roster Upload (request additional user credits via notice to Super Admin & Partner, no payment/pricing UI), and English/Marathi language switching.
4. **Employee / Learner (`EMPLOYEE`)**: Self-service training portal, statutory quiz submission (70% passing threshold), and verifiable certificate generation.

## 3. Database Schema (26 Models)
`GlobalPlatformSettings`, `SubscriptionPlan`, `Subscription`, `Company`, `CompanyAPIKey`, `CompanySettings`, `Role`, `Permission`, `RolePermission`, `UserRole`, `UserSession`, `User`, `Complaint`, `InternalCommitteeMember`, `Employee`, `TrainingRecord`, `AssessmentRecord`, `Webinar`, `ComplianceDocument`, `ImportJob`, `AuditLog`, `PaymentTransaction`, `ClusterKVStore`, `ClusterJob`, `ClusterEvent`, `ClientServiceRequest`.

## 4. API Surface (99 OpenAPI Paths)
- **Auth & Sessions** (`/api/v1/auth/*`): Password login (bcrypt 12-round + legacy SHA-256 auto-upgrade), Google OAuth 2.0 (authorized-only, `AUTO_PROVISION_GOOGLE_USERS=False`), logout with JTI session revocation, active session management, password complexity enforcement, lockout protection.
- **Super Admin** (`/api/v1/super-admin/*`): Companies CRUD, Users CRUD (`PATCH`/`DELETE` with instant session revocation), Service Request approval (auto-grants `assigned_seat_quota` on `CREDIT_APPROVAL_REQUEST`), System Health, Audit Logs.
- **Partner** (`/api/v1/partner/*`): Portfolio overview, assigned clients list, `GET /partner/service-requests`, branding customization, `POST /partner/clients/{id}/users` (enforces `403` for Partner roles).
- **Company & Dashboard** (`/api/v1/company/*`, `/api/v1/dashboard/*`): KPIs, department stats, assessment bands, webinars `mail-all` & `trigger-reminders` (with n8n Mail-to-List webhook dispatch), `POST /company/credits/request`, `POST /company/service-requests/upload-csv` (10MB + extension guard), `POST /import/csv` (10MB + extension guard, multi-alias CSV/XLSX parser).
- **Billing & Webhooks** (`/api/v1/billing/*`): Tiered seat pricing (`calculate_seat_pricing`), ACID `with_for_update()` fulfillment, Razorpay & Stripe webhook signature + amount + 5-min replay verification, PDF invoice generation.
- **Training & Learner** (`/api/v1/training/*`, `/api/v1/learner/*`): Statutory quiz (70% pass threshold), tamper-evident certificate verification.
- **Security Middleware** (`ProductionEnterpriseMiddleware`): Multi-tier sliding-window rate limiters (Auth 30/min, Billing 30/min, Sensitive 15/min, General API 240/min), OWASP security headers, correlation `X-Request-ID`.
