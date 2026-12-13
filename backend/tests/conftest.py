import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.api.deps import get_payment_gateway
from app.core.config import settings, validate_test_database_isolation
from app.db.base import Base
from app.db.session import build_engine, get_db
from app.main import app
from app.services.payment_gateway import FakePaymentGateway


@pytest.fixture(scope="session")
def db_engine():
    """Session-scoped PostgreSQL engine bound exclusively to TEST_DATABASE_URL."""
    validate_test_database_isolation(settings.DATABASE_URL, settings.TEST_DATABASE_URL)
    engine = build_engine(settings.normalized_test_database_url, use_null_pool=True)

    with engine.begin() as conn:
        conn.execute(text("SELECT 1"))

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    """Per-test transactional rollback using SQLAlchemy SAVEPOINTs."""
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
def fake_gateway():
    """Deterministic Razorpay test-mode gateway double with real HMAC signatures."""
    return FakePaymentGateway(
        key_id=settings.RAZORPAY_KEY_ID or "rzp_test_fake",
        key_secret=settings.RAZORPAY_KEY_SECRET or "fake_razorpay_secret",
    )


@pytest.fixture()
def client(db_session, fake_gateway):
    """FastAPI TestClient wired to the rolled-back Postgres session and fake payment gateway."""

    def override_get_db():
        yield db_session

    def override_get_payment_gateway():
        return fake_gateway

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_payment_gateway] = override_get_payment_gateway
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
