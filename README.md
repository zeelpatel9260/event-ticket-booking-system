# TicketVerse India — Event Ticket Booking System

A full-stack Event Ticket Booking System built for the Indian market (**INR `₹` pricing**), featuring **multi-section tiered seating** (e.g., VIP Lounge, Gold Stand, General Admission), **per-event tiered/no-refund cancellation policies**, **Razorpay Test-Mode payments and automated refunds**, **booking pause/resume & soft-delete data safety**, and a **Test-Driven Development (TDD)** workflow backed by **Supabase PostgreSQL**.

**Live Application:** https://ticketverse-india.vercel.app/

---

## Tech Stack

- **Backend:** Python, FastAPI, Sync SQLAlchemy 2.0, `psycopg` v3 (pooler-safe with `prepare_threshold=None`), Alembic, Argon2 (`pwdlib`), PyJWT, Razorpay Python SDK
- **Database:** PostgreSQL 17 on Supabase (Connection Pooler URIs for dev and isolated test DB)
- **Frontend:** React 19, Vite, Tailwind CSS v4, React Router, Lucide Icons, Razorpay Checkout SDK
- **Deployment:** Vercel Services (`vercel.json` multi-service routing for FastAPI `backend` + Vite SPA `frontend`)
- **Testing & Linting:** `pytest`, `pytest-cov`, `httpx2`, `ruff`

---

## Key Features Implemented

1. **Authentication & Role-Based Access Control:**
   - `POST /api/auth/register` normalizes emails, forbids `role` in public payloads (`422`), and registers regular `'user'` accounts.
   - `POST /api/auth/login` & `GET /api/auth/me` issue and validate Bearer JWTs.
   - Idempotent DB seed (`python -m app.db.seed`) provisions the default Admin account.
2. **Multi-Section Events, Descriptions & Search:**
   - Admins can create/edit events with custom seating tiers (`event_sections`, descriptions, and drag/arrow display ordering) or single-tier pricing (auto-creating `"General Admission"`).
   - Past dates/times are rejected on both frontend and backend (`400`) when creating or updating events.
   - Unique `event_code` enforced in both service layer and PostgreSQL (`409 Conflict`).
   - `GET /api/events` lists upcoming non-deleted events; `GET /api/events/search` filters by name, venue, category, date range, and section-aware `₹` price range (with Admin-only `include_deleted=true` to inspect soft-deleted events).
   - `POST /api/events/{id}/add-seats` supports single-tier and section-specific seat additions.
3. **Cancellation Policies, Razorpay Checkout, Bookings & Refunds:**
   - Admins define per-event cancellation policies (`90% >= 48h`, `50% >= 24h`, `100% anytime before start`, `No Refund`, or custom rules) when creating or updating events.
   - Users review the cancellation policy and must explicitly confirm acceptance before payment.
   - Users can select ticket quantities across **multiple seating sections** in a single checkout.
   - `POST /api/payments/create-order` creates an INR order in paise (`amount_paise`); `POST /api/payments/verify-and-book` (and `POST /api/events/{id}/book`) verifies Razorpay HMAC-SHA256 signatures, locks sections deterministically (`ORDER BY id FOR UPDATE`) to prevent deadlocks/overselling, snapshots prices & policy, and confirms the booking.
   - `GET /api/bookings/{id}/refund-preview` and `POST /api/bookings/{id}/cancel` preview and process policy-based refunds (`0%` no-refund skips Razorpay refund API) while restoring section & event seats.
4. **Admin Studio: Bookings Inspection, Pause/Resume, Bulk Cancel & Soft-Delete:**
   - **View Bookings:** Admins can inspect attendee details (`name`, `email`), itemized tickets, and payment/refund IDs per event (including historical bookings on soft-deleted events), and process either a **Full Refund (100%)** or **Policy Refund** (evaluated at current time or user's custom request time) with a live refund preview.
   - **Pause / Resume Bookings:** Admins can pause or resume ticket bookings for any event with confirmation dialogs (`POST /api/events/{id}/pause-booking` & `/resume-booking`).
   - **Soft Delete Everywhere:** No hard deletes (`deleted_at` across all tables). `DELETE /api/events/{id}` rejects with `409 Conflict` if active confirmed bookings exist; `POST /api/events/{id}/cancel-all-bookings` cancels all confirmed bookings, restores seats, and initiates refunds in one click.

---

## Screenshots

### User Portal — Explore Events
![Home Page](docs/images/Home%20Page.png)

### Multi-Section Booking & Cancellation Policy Confirmation
![Booking Popup](docs/images/Booking%20Popup.png)

### Razorpay Test-Mode Checkout
![Razorpay Gateway](docs/images/Razorpay%20Gateway.png)

### My Bookings & Refunds
![User My Bookings View](docs/images/User%20My%20Bookings%20View.png)

### Admin Studio — Event Management (Active, Paused & Soft-Deleted)
![Admin Event Management View](docs/images/Admin%20Event%20Management%20View.png)

### Admin Studio — Create / Edit Event, Sections & Cancellation Policy
![Admin Event Creation View](docs/images/Admin%20Event%20Creation%20View.png)

### Admin Studio — Event Bookings & Refund Preview
![Admin Event Booking List](docs/images/Admin%20Event%20Booking%20List.png)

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
Open `http://localhost:5173` in your browser (Vite proxies `/api` to `http://127.0.0.1:8000`).

To create a production build:
```powershell
npm run build
```

### 4. Vercel Multi-Service Deployment

- Root [vercel.json](vercel.json) defines `backend` (`root: "backend"`, `framework: "fastapi"`, `entrypoint: "app.main:app"`) on `/api/(.*)` and `frontend` (`root: "frontend"`, `framework: "vite"`) on `/(.*)` with SPA fallback to `/index.html`.
- Configure backend environment variables (`DATABASE_URL`, `JWT_SECRET_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `REQUIRE_RAZORPAY_FOR_BOOKING`, `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`) in Vercel Project Settings.

---

## Test Report

Latest verified backend run (`40 passed`, `0` warnings, `92%` statement coverage) and frontend production build (`vite build` succeeded) are documented in [docs/test-report.md](docs/test-report.md).

---

## My AI Usage

### AI Tools Used
- **Antigravity (Google Gemini coding agent)** inside the IDE for planning, TDD test authoring, backend/frontend implementation, debugging, and Vercel deployment configuration.

### How I Used AI
- **Architecture & Database Planning:** Collaborated on [docs/01-architecture-and-folder-structure.md](docs/01-architecture-and-folder-structure.md), [docs/02-database-schema.md](docs/02-database-schema.md), [docs/03-api-and-business-rules.md](docs/03-api-and-business-rules.md), and [docs/04-tdd-and-supabase-test-setup.md](docs/04-tdd-and-supabase-test-setup.md) to plan Supabase connection pooling (`prepare_threshold=None`), multi-section seating tiers, INR pricing, Razorpay test-mode integration, cancellation policies, and soft-delete rules before writing application code.
- **Test-Driven Development (Red-Green-Refactor):** Directed the agent to write failing unit and real-Postgres integration tests first (`tests/unit/` and `tests/integration/`), reviewed and verified Red failures and Green passes slice by slice, and approved each Git commit with `Co-authored-by: Antigravity <antigravity@google.com>`.
- **Iterative Feature Enhancements & Debugging:** Added per-event cancellation policies, user policy confirmation, admin booking inspection with full/policy/custom-time refund previews, booking pause/resume with confirmation dialogs, soft-deleted admin visibility, URL query encoding fixes, `httpx2` warning cleanup, and Vercel Services SPA fallback routing.

### Reflection on AI Impact
- AI significantly accelerated scaffolding, SQLAlchemy/Alembic boilerplate, and multi-section React/Tailwind UI construction, while enforcing strict Red-Green-Refactor verification, manual UI testing, and commit-by-commit review kept business logic, database constraints, and security boundaries reliable.
