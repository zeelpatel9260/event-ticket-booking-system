# Backend Test & Coverage Report

**Command Run (from `backend/`):**
```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing -v
```

**Environment:**
- Python `3.15.2` (`backend/.venv`)
- Real PostgreSQL `17.12` on Supabase (`TEST_DATABASE_URL`, isolated from `DATABASE_URL` via `validate_test_database_isolation`)
- `FakePaymentGateway` for deterministic Razorpay HMAC-SHA256 signature & refund verification

**Results:**
- **Ruff Lint:** `All checks passed!`
- **Pytest:** `33 passed in 425.32s (0:07:05)` (0 warnings, 0 skipped)
- **Overall Coverage:** `92%` (`1140` statements, `89` missed)

| Test Suite | Scope | Result |
|---|---|---|
| `tests/unit/test_config.py` | Pooler URI normalization, CORS parsing, INR default, DB isolation guard | `4 passed` |
| `tests/unit/test_health.py` | `/api/health` status & INR currency | `1 passed` |
| `tests/unit/test_schemas_and_gateway.py` | Public `role` rejection, multi-section validation, strict whole-int tickets, paise conversion & HMAC signatures | `5 passed` |
| `tests/unit/test_security.py` | Argon2 password hashing & JWT encode/decode/expiry | `3 passed` |
| `tests/integration/test_models_and_seed.py` | Real Supabase constraints (`UNIQUE event_code`, `CHECK seats >= 0`, `CHECK currency = 'INR'`, `CHECK tickets >= 1`) & idempotent Admin seed | `3 passed` |
| `tests/integration/test_auth.py` | `/api/auth/register`, `/api/auth/login`, `/api/auth/me`, soft-deleted user rejection, `require_admin` | `5 passed` |
| `tests/integration/test_events.py` | Single & multi-section events CRUD, `409` duplicate `event_code`, upcoming listing, INR price/date/category/venue search, `add-seats` | `5 passed` |
| `tests/integration/test_bookings_and_payments.py` | Razorpay `create-order` & `verify-and-book`, price snapshot immutability, signature/replay/ownership guards, `402` payment guard vs PDF mode, user cancel + Razorpay refund + seat restoration | `5 passed` |
| `tests/integration/test_admin_bulk_cancel_and_soft_delete.py` | `409` delete guard with active bookings, single-click `cancel-all-bookings` + idempotent Razorpay refunds, soft delete (`deleted_at`) | `2 passed` |

**Frontend Production Build:**
- Command: `npm run build` (`vite v6.4.6` in `frontend/`)
- Result: `✓ built in 10.03s` (`dist/index.html`, `dist/assets/index-4_iCL0DI.css`, `dist/assets/index-CIy7tdVY.js`)
