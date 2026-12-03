# Test Execution Report

**Execution Date**: 2026-12-03  
**Environment**: Windows 11, Python 3.10.13, FastAPI TestClient, SQLAlchemy 2.0, Next.js 16 (TypeScript)

## 1. Execution Summary
| Test Suite | Executed | Passed | Failed | Duration | Exit Code |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `qa_audit/UNIT_TESTS/` | 11 | 11 | 0 | ~0.8s | 0 |
| `qa_audit/INTEGRATION_TESTS/` | 4 | 4 | 0 | ~7.4s | 0 |
| `qa_audit/END_TO_END_TESTS/` | 1 | 1 | 0 | ~2.1s | 0 |
| `qa_audit/SECURITY_TESTS/` | 8 | 8 | 0 | ~9.2s | 0 |
| `qa_audit/PERFORMANCE_TESTS/` | 1 | 1 | 0 | ~2.8s | 0 |
| **Subtotal (`qa_audit/` New Suites)** | **25** | **25** | **0** | **22.37s** | **0** |
| `backend/app/tests/` (Existing Regression Suite) | 40 | 40 | 0 | ~34.7s | 0 |
| Frontend TypeScript Check (`npx tsc --noEmit`) | All `.ts/.tsx` | PASS | 0 | ~11s | 0 |
| **GRAND TOTAL** | **65 Automated Tests + TS Check** | **65** | **0** | — | **0** |

## 2. Independent Oracle Verification
- **Seat Pricing Oracle (`TC-U03`, `TC-U04`)**: Verified across 8 boundary points (`-5, 0, 1, 19, 20, 99, 100, 500`) in both `INR` and `USD` (16 total assertions). 100% exact match with independent formula.
- **UTC ISO-8601 Oracle (`TC-U05`)**: Verified naive, IST (`+05:30`), and `None` timestamps. 100% exact match.
- **Credit Approval Idempotency (`TC-I02..I04`)**: Verified `+25` seat increment on first approval and `0` on duplicate approval, with full DB restoration verified.
- **Latency SLA (`TC-P01`)**: 20 concurrent `/health/live` requests across 10 worker threads achieved 100% HTTP 200 and P95 < 2000ms.
