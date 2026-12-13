from functools import lru_cache

from app.core.config import settings
from app.services.payment_gateway import PaymentGateway, RazorpayGateway


@lru_cache
def get_payment_gateway() -> PaymentGateway:
    """Provide the configured Razorpay test-mode payment gateway."""
    return RazorpayGateway(
        key_id=settings.RAZORPAY_KEY_ID,
        key_secret=settings.RAZORPAY_KEY_SECRET,
    )
