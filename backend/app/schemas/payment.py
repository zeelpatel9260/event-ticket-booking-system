import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from app.schemas.booking import BookingItemRequest


class CreateOrderRequest(BaseModel):
    event_id: uuid.UUID
    tickets: StrictInt | None = Field(default=None, ge=1)
    section_id: uuid.UUID | None = None
    items: list[BookingItemRequest] | None = None
    accepted_cancellation_policy: bool = True

    @field_validator("accepted_cancellation_policy")
    @classmethod
    def must_accept_policy(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must confirm the event cancellation policy before booking.")
        return value

    @model_validator(mode="after")
    def validate_selection(self) -> "CreateOrderRequest":
        if self.items is not None:
            if len(self.items) == 0:
                raise ValueError("Order must include at least one section item.")
            seen: set[uuid.UUID] = set()
            for item in self.items:
                if item.section_id in seen:
                    raise ValueError("Duplicate section_id in order items.")
                seen.add(item.section_id)
            if self.tickets is not None or self.section_id is not None:
                raise ValueError("Provide either 'items' or 'tickets', not both.")
        elif self.tickets is None:
            raise ValueError("Provide either 'tickets' or 'items'.")
        return self


class CreateOrderResponse(BaseModel):
    payment_id: uuid.UUID
    razorpay_order_id: str
    razorpay_key_id: str
    amount: Decimal
    amount_paise: int
    currency: str = "INR"
    event_id: uuid.UUID
    event_name: str
    items: list[dict]


class VerifyPaymentAndBookRequest(BaseModel):
    razorpay_order_id: str = Field(min_length=1, max_length=100)
    razorpay_payment_id: str = Field(min_length=1, max_length=100)
    razorpay_signature: str = Field(min_length=1, max_length=255)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    event_id: uuid.UUID
    gateway: str
    currency: str
    amount: Decimal
    amount_paise: int
    razorpay_order_id: str
    razorpay_payment_id: str | None
    razorpay_refund_id: str | None
    status: str
    refund_amount: Decimal
    refunded_at: datetime | None
    created_at: datetime
