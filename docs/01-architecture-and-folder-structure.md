# Architecture & Folder Structure Plan

## 1. Tech Stack Overview

| Layer | Technology | Notes |
|---|---|---|
| **Backend API** | Python + FastAPI | RESTful API with OpenAPI docs & strict Pydantic v2 validation |
| **ORM & Migrations** | Sync SQLAlchemy 2.0 + Alembic | Explicit transaction control & `SELECT ... FOR UPDATE` row locking |
| **PostgreSQL Driver** | `psycopg` (v3, sync) | Configured with `prepare_threshold=None` for Supabase connection pooler compatibility |
| **Database** | PostgreSQL on Supabase | Connection pooling URI for both app (`DATABASE_URL`) and tests (`TEST_DATABASE_URL`) |
| **Authentication** | JWT (Bearer tokens) + Argon2/bcrypt | Role-based access control (`user`, `admin`) |
| **Payments** | Razorpay (Test Mode, `INR`) | Order creation, hosted Checkout redirect/modal, HMAC signature verification, & API refunds |
| **Testing** | `pytest` + FastAPI `TestClient` + Coverage | TDD Red-Green-Refactor against a dedicated Supabase PostgreSQL test database |
| **Frontend** | React + Vite + Tailwind CSS | Modern responsive SPA consuming the REST API |

---

## 2. Repository Folder Structure

```text
event-ticket-booking-system/
├── README.md                          # Project overview, local setup, screenshots, test report, "My AI Usage"
├── .gitignore                         # Ignore .env, .venv, node_modules, __pycache__, coverage artifacts
├── docs/                              # Architecture, schema, API spec, TDD plan, & assessment PDF
│   ├── Event Ticket Booking System Incubyte Assessment.pdf
│   ├── 01-architecture-and-folder-structure.md
│   ├── 02-database-schema.md
│   ├── 03-api-and-business-rules.md
│   └── 04-tdd-and-supabase-test-setup.md
├── prompts/                           # Unedited AI chat history exports (required deliverable)
├── backend/
│   ├── pyproject.toml                 # Python dependencies, pytest config, ruff/coverage settings
│   ├── alembic.ini                    # Alembic migration configuration
│   ├── alembic/
│   │   ├── env.py                     # Uses app SQLAlchemy Base & DATABASE_URL
│   │   └── versions/                  # Versioned PostgreSQL migrations
│   ├── .env.example                   # Template for DATABASE_URL, TEST_DATABASE_URL, JWT & seed admin vars
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI app factory, CORS, lifespan, exception handlers, routers
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic BaseSettings (DB pool settings, JWT, admin seed config)
│   │   │   ├── security.py            # Password hashing/verification & JWT create/decode
│   │   │   └── exceptions.py          # Domain exception hierarchy mapped to HTTP 400/401/403/404/409/422
│   │   ├── db/
│   │   │   ├── base.py                # DeclarativeBase, UUID primary key & Timestamp/SoftDelete mixins
│   │   │   ├── session.py             # Sync SQLAlchemy Engine (Supabase pooler-safe), SessionLocal, get_db
│   │   │   └── seed.py                # Idempotent CLI/module to seed the default Admin user
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py                # User ORM model
│   │   │   ├── event.py               # Event & EventSection ORM models (INR pricing)
│   │   │   ├── booking.py             # Booking & BookingItem ORM models (with refund tracking fields)
│   │   │   └── payment.py             # Payment ORM model (Razorpay order/payment/refund tracking)
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py                # RegisterRequest (forbids role), LoginRequest, TokenResponse, UserOut
│   │   │   ├── event.py               # EventCreate, EventUpdate, EventOut, AddSeatsRequest, EventSearchParams
│   │   │   ├── booking.py             # BookTicketsRequest, BookingOut, BulkCancelResponse
│   │   │   └── payment.py             # CreateOrderRequest/Response, PaymentVerifyRequest, PaymentOut
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── user_repository.py     # User lookup/creation (filters deleted_at IS NULL)
│   │   │   ├── event_repository.py    # Event CRUD, search filters, FOR UPDATE locking, soft-delete
│   │   │   ├── booking_repository.py  # Booking creation, user listing, cancel & bulk-cancel queries
│   │   │   └── payment_repository.py  # Payment order/capture/refund persistence
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py        # Registration (forces role='user'), login, credential verification
│   │   │   ├── event_service.py       # Unique event_code check, soft-delete guard (409 if active bookings), add-seats
│   │   │   ├── payment_gateway.py     # PaymentGateway protocol + RazorpayGateway (test mode) + TestPaymentGateway
│   │   │   └── booking_service.py     # Ticket validation, past-event check, price snapshot, payment verify, cancel & refund
│   │   └── api/
│   │       ├── __init__.py
│   │       ├── deps.py                # get_current_user, require_admin, get_payment_gateway dependencies
│   │       └── routes/
│   │           ├── __init__.py
│   │           ├── auth.py            # /api/auth/register, /api/auth/login
│   │           ├── events.py          # /api/events/* (including /search, /book, /add-seats, /cancel-all-bookings)
│   │           ├── bookings.py        # /api/bookings/me, /api/bookings/:id/cancel
│   │           └── payments.py        # /api/payments/create-order, /api/payments/verify-and-book, /api/payments/me
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py                # Real Supabase test DB engine, savepoint rollback fixtures, TestClient
│       ├── factories.py               # Helper builders for users, admins, upcoming/past events, bookings
│       ├── unit/                      # Pure unit tests (security, schemas, validation helpers)
│       └── integration/               # End-to-end API + real PostgreSQL tests
│           ├── test_auth.py
│           ├── test_events.py
│           ├── test_bookings.py
│           └── test_admin_bulk_cancel_and_soft_delete.py
└── frontend/
    ├── package.json
    ├── index.html
    ├── vite.config.js
    ├── .env.example                   # VITE_API_BASE_URL
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css                  # Tailwind CSS entry
        ├── api/
        │   ├── client.js              # Fetch/Axios wrapper with Bearer token & unified error parsing
        │   ├── auth.js
        │   ├── events.js
        │   ├── bookings.js
        │   └── payments.js            # Razorpay order creation, verification & payment history
        ├── utils/
        │   ├── currency.js            # INR (₹) formatter using en-IN locale
        │   └── razorpay.js            # Razorpay Checkout script loader & gateway launch helper
        ├── context/
        │   └── AuthContext.jsx        # Logged-in user, role, token persistence & logout
        ├── components/
        │   ├── Navbar.jsx
        │   ├── ProtectedRoute.jsx
        │   ├── EventCard.jsx          # Upcoming event card (₹ prices, Book button disabled if sold out / started)
        │   ├── EventFilters.jsx       # Search by name, venue, category, date range, ₹ price range
        │   ├── BookTicketsModal.jsx   # Multi-section tier picker + Razorpay Checkout launch
        │   ├── AdminEventFormModal.jsx # Create/Edit event + dynamic seating tiers in ₹
        │   ├── AdminAddSeatsModal.jsx
        │   └── ConfirmDialog.jsx      # Used for delete / bulk cancel & Razorpay refund confirmations
        └── pages/
            ├── LoginPage.jsx
            ├── RegisterPage.jsx
            ├── EventsDashboardPage.jsx
            ├── MyBookingsPage.jsx     # Itemized tickets, ₹ totals, payment & refund status, Cancel button
            ├── PaymentCallbackPage.jsx # Handles Razorpay redirect callback & confirmation display
            └── AdminEventsPage.jsx    # Create/Edit/Soft-Delete events, Add Seats, 1-click Cancel All + Refund
```

---

## 3. SOLID Design Principles Applied

1. **Single Responsibility Principle (SRP):**
   - **Routes (`api/routes/`)** handle HTTP request/response serialization, status codes, and dependency injection only.
   - **Services (`services/`)** encapsulate business rules (unique `event_code`, past-event guards, seat availability math, refund initiation, `409 Conflict` delete guard).
   - **Repositories (`repositories/`)** handle SQLAlchemy queries, `deleted_at IS NULL` scoping, and PostgreSQL row locking.
2. **Open/Closed & Dependency Inversion:**
   - Routes depend on service abstractions and FastAPI dependencies (`get_db`, `get_current_user`, `require_admin`), making testing via dependency overrides clean and deterministic.
3. **Uniform Error Handling:**
   - Services raise domain exceptions (`ConflictError`, `NotFoundError`, `ForbiddenError`, `ValidationError`, `UnauthorizedError`), which FastAPI global exception handlers translate into consistent JSON error responses.
