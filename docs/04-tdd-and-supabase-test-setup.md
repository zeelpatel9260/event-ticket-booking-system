# TDD & Real Supabase PostgreSQL Test DB Setup

## 1. Connecting Sync SQLAlchemy 2.0 + `psycopg` to Supabase Connection Pooler

Supabase exposes a pooled PostgreSQL connection string (Supavisor / PgBouncer, commonly on port `6543` in transaction mode or `5432` in session mode).

### Key Configuration (`app/db/session.py`)
1. **Driver Prefix:** Normalize `postgres://` or `postgresql://` to `postgresql+psycopg://` so SQLAlchemy uses `psycopg` (v3).
2. **Disable Prepared Statements for Pooler Compatibility:**
   `psycopg` v3 automatically creates server-side prepared statements after 5 executions of the same query. On PgBouncer/Supavisor transaction pooling, prepared statements fail with `DuplicatePreparedStatement`.
   Pass:
   ```python
   connect_args={"prepare_threshold": None}
   ```
   (and `sslmode=require` via URI query parameter or `connect_args` as required by Supabase).
3. **Pooling Strategy:**
   - Default app engine uses `QueuePool` with `pool_pre_ping=True`, `pool_recycle=300`, `pool_size=5`, `max_overflow=10` (with an option `DB_USE_NULL_POOL=true` to switch to `NullPool` if running in stateless/transaction-pooled mode).

---

## 2. Real Supabase Test Database Configuration (`pytest`)

Tests run exclusively against a **dedicated Supabase test database** configured via `TEST_DATABASE_URL` (never the dev/prod `DATABASE_URL`).

### Why Savepoint Isolation Is Ideal for Remote Supabase Testing
Running `DROP TABLE` / `CREATE TABLE` before every individual test against a remote Supabase database would add heavy network round-trip latency. Instead:

1. **Session-scoped `db_engine` fixture (`conftest.py`):**
   - Validates `TEST_DATABASE_URL` is set and distinct from `DATABASE_URL` (safety guard so tests can never accidentally wipe dev/prod data).
   - Runs schema synchronization once per `pytest` session (`Base.metadata.drop_all` + `Base.metadata.create_all`, or `alembic upgrade head` against the test DB).
2. **Function-scoped `db_session` fixture (`join_transaction_mode="create_savepoint"`):**
   - Opens one DB connection and starts an outer transaction before each test.
   - Binds the SQLAlchemy `Session` with `join_transaction_mode="create_savepoint"`.
   - When application services/repositories call `db.commit()`, SQLAlchemy only releases an inner `SAVEPOINT`—it never commits to the remote Supabase test DB.
   - At the end of the test, the outer transaction rolls back cleanly in a single round-trip, leaving the test DB pristine for the next test.
3. **FastAPI `client` fixture:**
   - Overrides `app.dependency_overrides[get_db]` to yield `db_session`.
   - Uses `fastapi.testclient.TestClient(app)` so every test executes real HTTP routing, Pydantic validation, JWT auth, SQL queries, `CHECK` constraints, `UNIQUE` constraints, and `SELECT ... FOR UPDATE`.
4. **Razorpay Test-Mode Gateway Isolation:**
   - Inject `PaymentGateway` via FastAPI dependency `get_payment_gateway`.
   - In `pytest`, override `get_payment_gateway` with a deterministic `FakePaymentGateway` (computes real HMAC-SHA256 signatures with a test secret so signature verification logic is genuinely tested without external HTTP calls to Razorpay).
   - Unit tests also verify `RazorpayGateway` order/refund payload construction (paise conversion, `currency="INR"`).
5. **Concurrency / Multi-Session Tests (Optional Marker):**
   - Any test specifically verifying two separate DB connections racing for the last seat uses a dedicated `@pytest.mark.concurrency` fixture without the outer rollback transaction and cleans up rows afterwards.

### Reference `conftest.py` Pattern

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture(scope="session")
def db_engine():
    assert settings.TEST_DATABASE_URL, "TEST_DATABASE_URL must be set"
    assert settings.TEST_DATABASE_URL != settings.DATABASE_URL, (
        "TEST_DATABASE_URL must not match DATABASE_URL"
    )
    engine = create_engine(
        settings.TEST_DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"prepare_threshold": None},
    )
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
```

---

## 3. Red-Green-Refactor TDD Workflow & Assessment Process

1. **Incremental Vertical Slices (Red -> Green -> Refactor):**
   - **Slice 1:** Project bootstrap, Supabase DB connection, health check, & Admin seed script.
   - **Slice 2:** Auth (`POST /api/auth/register`, `POST /api/auth/login`, role guard forbidding `role` in public register payload).
   - **Slice 3:** Multi-section Events CRUD & INR search (`POST /api/events`, `GET /api/events`, `GET /api/events/search`, `PUT /api/events/:id`).
   - **Slice 4:** Bookings & multi-section seat rules (`POST /api/events/:id/book`, `POST /api/events/:id/add-seats`, `GET /api/bookings/me`, `POST /api/bookings/:id/cancel`).
   - **Slice 5:** Razorpay Test-Mode Payments & Refunds (`POST /api/payments/create-order`, `POST /api/payments/verify-and-book`, `GET /api/payments/me`, Razorpay refund on cancel).
   - **Slice 6:** Admin bulk-cancel + Razorpay refund initiation (`POST /api/events/:id/cancel-all-bookings`) & soft-delete guard (`DELETE /api/events/:id` returning `409` if active bookings exist).
   - **Slice 7:** React + Tailwind SPA (INR `₹` UI, multi-section tier selector, Razorpay Checkout redirect/gateway, My Bookings & Admin dashboard).
2. **Commit History Requirements (per Assessment PDF):**
   - Commit Red (failing test), Green (implementation passing test), and Refactor steps clearly so the Git history demonstrates authentic TDD.
   - Include the AI co-author trailer when AI assistance is used:
     ```text
     Co-authored-by: Antigravity <AI@users.noreply.github.com>
     ```
3. **Deliverables Checklist:**
   - Fresh Git repository with commits dated after receiving the assessment.
   - `prompts/` directory containing raw, unedited AI chat history exports.
   - `README.md` with setup instructions, screenshots, test report, and `"My AI Usage"` section.
