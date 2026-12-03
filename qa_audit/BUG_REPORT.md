# Bug Report & Defect Resolution Log

All defects below were discovered during live automated test execution, reproduced, root-caused, fixed, and verified via regression tests.

## BUG-001: `NameError: name 'settings' is not defined` in `_dispatch_n8n_mail_webhook`
- **Severity**: Critical (Production 500 crash on Webinar Mail-to-List & Reminders)
- **Affected File**: `backend/app/api/v1/endpoints.py:360`
- **Discovered By**: `qa_audit/UNIT_TESTS/test_business_rules_oracle.py::test_tc_u06_n8n_webhook_url_scheme_validation`
- **Root Cause**: `_dispatch_n8n_mail_webhook` referenced `settings.N8N_MAIL_WEBHOOK_URL`, but `settings` was not imported from `app.core.config` in `endpoints.py`.
- **Fix Applied**: Added `from app.core.config import settings` to `backend/app/api/v1/endpoints.py`.
- **Verification**: Re-ran `test_tc_u06_n8n_webhook_url_scheme_validation` -> **PASSED**.

## BUG-002: `NameError: name 'datetime' is not defined` in `mail_all_webinar_attendees` & `trigger_webinar_reminders`
- **Severity**: Critical (Production 500 crash on Webinar Mail-to-List & Reminders)
- **Affected File**: `backend/app/api/v1/endpoints.py:419`
- **Discovered By**: `qa_audit/INTEGRATION_TESTS/test_api_and_credits_integration.py::test_tc_i05_webinar_mail_and_reminders_n8n_response_contract`
- **Root Cause**: `endpoints.py` used `datetime.utcnow()` without importing `datetime` at the top of the module.
- **Fix Applied**: Added `from datetime import datetime` to `backend/app/api/v1/endpoints.py`.
- **Verification**: Re-ran `test_tc_i05_webinar_mail_and_reminders_n8n_response_contract` -> **PASSED**.

## Open / Remaining Defects
- **None** in tested backend APIs or TypeScript compilation.
- **Advisory Note**: Next.js `16.4.3` flagged a security advisory during `next build`; upgrading Next.js via `next upgrade --agent=security` is recommended as a planned maintenance task.
