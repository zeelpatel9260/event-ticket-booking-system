# TicketVerse India — Event Ticket Booking System

A full-stack Event Ticket Booking System built for the Indian market (**INR `₹` pricing**), featuring **multi-section tiered seating** (e.g., VIP Lounge, Gold Stand, General Admission), **Razorpay Test-Mode payments and automated refunds**, **soft-delete data safety**, and a **Test-Driven Development (TDD)** workflow backed by a real **Supabase PostgreSQL** database.

---

## Tech Stack

- **Backend:** Python 3.15, FastAPI, Sync SQLAlchemy 2.0, `psycopg` v3 (pooler-safe with `prepare_threshold=None`), Alembic, Argon2 (`pwdlib`), PyJWT, Razorpay Python SDK
- **Database:** PostgreSQL 17 on Supabase (Connection Pooler URIs for both dev and isolated test DB)
- **Frontend:** React 19, Vite, Tailwind CSS v4, React Router, Lucide Icons, Razorpay Checkout SDK
- **Testing & Linting:** `pytest`, `pytest-cov`, `httpx2`, `ruff`

---

## Key Features Implemented

1. **Authentication & Role-Based Access Control:**
   - `POST /api/auth/register` normalizes emails, forbids `role` in public payloads (`422`), and registers regular `'user'` accounts.
   - `POST /api/auth/login` & `GET /api/auth/me` issue and validate Bearer JWTs.
   - Idempotent DB seed (`python -m app.db.seed`) provisions the default Admin account.
2. **Multi-Section Events & INR (`₹`) Search:**
   - Admins can create/edit events with custom seating tiers (`event_sections`) or single-tier pricing (auto-creating `"General Admission"`).
   - Unique `event_code` enforced in both service layer and PostgreSQL (`409 Conflict`).
   - `GET /api/events` lists upcoming non-deleted events; `GET /api/events/search` filters by name, venue, category, date range, and section-aware INR price range.
   - `POST /api/events/{id}/add-seats` supports single-tier and section-specific seat additions.
3. **Razorpay Test-Mode Checkout, Multi-Section Bookings & Refunds:**
   - Users can select ticket quantities across **multiple seating sections** in a single checkout.
   - `POST /api/payments/create-order` creates an INR order in paise (`amount_paise`).
   - `POST /api/payments/verify-and-book` (and `POST /api/events/{id}/book`) verifies Razorpay HMAC-SHA256 signatures, locks sections deterministically (`ORDER BY id FOR UPDATE`) to prevent deadlocks/overselling, snapshots INR prices (`booking_items` & `bookings`), and confirms the booking.
   - `POST /api/bookings/{id}/cancel` cancels before event start, restores section & event seats, and triggers a Razorpay Test-Mode refund (`razorpay_refund_id` recorded).
4. **Admin Single-Click Bulk Cancel & Protected Soft-Delete:**
   - No hard deletes anywhere (`deleted_at` soft-delete pattern across all tables).
   - `DELETE /api/events/{id}` rejects with `409 Conflict` if active confirmed bookings exist.
   - `POST /api/events/{id}/cancel-all-bookings` cancels all confirmed bookings for an event in one click, restores seats, and initiates Razorpay refunds for every paid booking before soft-deleting the event.

---

## Local Setup & Running Instructions

### 1. Backend Setup (`backend/`)

```powershell
cd backend
uv sync --python 3.15
Copy-Item .env.example .env
```

Update `backend/.env` with your **Supabase connection pooler strings** and **Razorpay Test Mode keys**:
- `DATABASE_URL` (dev Supabase pooler URI)
- `TEST_DATABASE_URL` (separate test Supabase pooler URI — must differ from `DATABASE_URL`)
- `RAZORPAY_KEY_ID` (`rzp_test_...`) and `RAZORPAY_KEY_SECRET`
- `JWT_SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`

Apply database migrations and seed the default admin user:
```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
```

Start the FastAPI backend server:
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API docs are available at `http://localhost:8000/docs`.

### 2. Running the Backend Test Suite (`pytest` + Real Supabase Test DB)

```powershell
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing -v
```

### 3. Frontend Setup (`frontend/`)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```
Open `http://localhost:5173` in your browser.

To create a production build:
```powershell
npm run build
```

---

## Test Report

Latest verified backend run (`33 passed`, `0` warnings, `92%` statement coverage) and frontend production build (`vite build` succeeded) are documented in [docs/test-report.md](docs/test-report.md).

---

## Screenshots

*(Add screenshots of your running application—Events Dashboard, Multi-Section Razorpay Checkout, My Bookings & Refunds, and Admin Studio—here before final submission.)*

---

## My AI Usage

### AI Tools Used
- **Antigravity (Google Gemini coding agent)** inside the IDE for planning, TDD test authoring, backend/frontend implementation, and debugging.

### How I Used AI
- **Architecture & Database Planning:** Collaborated on [docs/01-architecture-and-folder-structure.md](docs/01-architecture-and-folder-structure.md), [docs/02-database-schema.md](docs/02-database-schema.md), [docs/03-api-and-business-rules.md](docs/03-api-and-business-rules.md), and [docs/04-tdd-and-supabase-test-setup.md](docs/04-tdd-and-supabase-test-setup.md) to plan Supabase connection pooling (`prepare_threshold=None`), multi-section seating tiers, INR pricing, Razorpay test-mode integration, and soft-delete rules before writing application code.
- **Test-Driven Development (Red-Green-Refactor):** Directed the agent to write failing unit and real-Postgres integration tests first (`tests/unit/` and `tests/integration/`), reviewed and verified Red failures and Green passes slice by slice, and approved each Git commit with `Co-authored-by: Antigravity <antigravity@google.com>`.
- **Debugging & Hardening:** Diagnosed URL `+00:00` query encoding in date-range search tests, solved Ruff `B008` warnings via `Annotated[..., Depends(...)]`, resolved `StarletteDeprecationWarning` by switching from `httpx` to `httpx2`, and optimized `conftest.py` pooled connections + `checkfirst=True` for reliable remote Supabase test execution.

### Reflection on AI Impact
- AI significantly accelerated scaffolding, SQLAlchemy/Alembic boilerplate, and multi-section React/Tailwind UI construction, while enforcing strict Red-Green-Refactor verification and manual review kept business logic, database constraints, and security boundaries (role restrictions, HMAC verification, deadlock-safe `FOR UPDATE` locking) reliable.
