import hashlib
import hmac
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Protocol

import razorpay

from app.core.exceptions import ValidationError


def to_paise(amount_inr: Decimal) -> int:
    """Convert an INR Decimal amount into integer paise for Razorpay."""
    if amount_inr < Decimal("0"):
        raise ValidationError("Amount must be non-negative.")
    quantized = amount_inr.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(quantized * 100)


def verify_razorpay_signature(
    order_id: str,
    payment_id: str,
    signature: str,
    key_secret: str,
) -> None:
    """Verify Razorpay Checkout HMAC-SHA256 signature."""
    payload = f"{order_id}|{payment_id}".encode()
    expected = hmac.new(key_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ValidationError("Invalid Razorpay payment signature.")


class PaymentGateway(Protocol):
    key_id: str

    def create_order(self, amount_paise: int, currency: str, receipt: str) -> dict[str, Any]: ...

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> None: ...

    def refund_payment(
        self,
        payment_id: str,
        amount_paise: int,
        notes: dict[str, str] | None = None,
    ) -> dict[str, Any]: ...


class RazorpayGateway:
    """Real Razorpay Test-Mode client wrapper."""

    def __init__(self, key_id: str, key_secret: str) -> None:
        self.key_id = key_id
        self._key_secret = key_secret
        self._client = razorpay.Client(auth=(key_id, key_secret))

    def create_order(self, amount_paise: int, currency: str, receipt: str) -> dict[str, Any]:
        if currency != "INR":
            raise ValidationError("Only INR currency is supported.")
        return self._client.order.create(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt[:40],
                "payment_capture": 1,
            }
        )

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> None:
        verify_razorpay_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
            key_secret=self._key_secret,
        )

    def refund_payment(
        self,
        payment_id: str,
        amount_paise: int,
        notes: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"amount": amount_paise, "speed": "normal"}
        if notes:
            payload["notes"] = notes
        return self._client.payment.refund(payment_id, payload)


class FakePaymentGateway:
    """Deterministic in-memory Razorpay test-mode gateway for fast automated TDD."""

    def __init__(
        self,
        key_id: str = "rzp_test_fake_key",
        key_secret: str = "fake_razorpay_secret",
    ) -> None:
        self.key_id = key_id
        self.key_secret = key_secret
        self.orders: list[dict[str, Any]] = []
        self.refunds: list[dict[str, Any]] = []

    def create_order(self, amount_paise: int, currency: str, receipt: str) -> dict[str, Any]:
        if currency != "INR":
            raise ValidationError("Only INR currency is supported.")
        order = {
            "id": f"order_test_{uuid.uuid4().hex[:12]}",
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt[:40],
            "status": "created",
        }
        self.orders.append(order)
        return order

    def sign_payment(self, order_id: str, payment_id: str) -> str:
        payload = f"{order_id}|{payment_id}".encode()
        return hmac.new(self.key_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> None:
        verify_razorpay_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
            key_secret=self.key_secret,
        )

    def refund_payment(
        self,
        payment_id: str,
        amount_paise: int,
        notes: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        refund = {
            "id": f"rfnd_test_{uuid.uuid4().hex[:12]}",
            "payment_id": payment_id,
            "amount": amount_paise,
            "currency": "INR",
            "status": "processed",
            "notes": notes or {},
        }
        self.refunds.append(refund)
        return refund
