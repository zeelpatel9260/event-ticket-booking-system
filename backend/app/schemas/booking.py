import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class BookingItemRequest(BaseModel):
    section_id: uuid.UUID
    tickets: StrictInt = Field(ge=1)


class BookTicketsRequest(BaseModel):
    tickets: StrictInt | None = Field(default=None, ge=1)
    section_id: uuid.UUID | None = None
    items: list[BookingItemRequest] | None = None
    accepted_cancellation_policy: bool = True

    razorpay_order_id: str | None = None
    razorpay_payment_id: str | None = None
    razorpay_signature: str | None = None

    @field_validator("accepted_cancellation_policy")
    @classmethod
    def must_accept_policy(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must confirm the event cancellation policy before booking.")
        return value

    @model_validator(mode="after")
    def validate_selection(self) -> "BookTicketsRequest":
        if self.items is not None:
            if len(self.items) == 0:
                raise ValueError("Booking must include at least one section item.")
            seen: set[uuid.UUID] = set()
            for item in self.items:
                if item.section_id in seen:
                    raise ValueError("Duplicate section_id in booking items.")
                seen.add(item.section_id)
            if self.tickets is not None or self.section_id is not None:
                raise ValueError("Provide either 'items' or 'tickets', not both.")
        elif self.tickets is None:
            raise ValueError("Provide either 'tickets' or 'items'.")
        return self


class BookingItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    section_id: uuid.UUID
    section_name_snapshot: str
    unit_price_snapshot: Decimal
    tickets: int
    subtotal_price: Decimal


class BookingUserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str


class BookingEventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    name: str
    venue: str
    category: str
    event_datetime: datetime
    currency: str
    is_booking_paused: bool = False
    cancellation_policy: dict[str, Any] | None = None


class BookingPaymentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    razorpay_order_id: str
    razorpay_payment_id: str | None
    razorpay_refund_id: str | None
    status: str
    currency: str
    amount: Decimal
    refund_amount: Decimal


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    event_id: uuid.UUID
    payment_id: uuid.UUID | None = None
    tickets: int
    currency: str
    total_price: Decimal
    status: str
    booked_at: datetime
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    refund_status: str
    refund_amount: Decimal
    refund_initiated_at: datetime | None = None
    cancellation_policy_snapshot: dict[str, Any] | None = None
    policy_accepted_at: datetime | None = None
    items: list[BookingItemOut] = []
    event: BookingEventSummary | None = None
    payment: BookingPaymentSummary | None = None
    user: BookingUserSummary | None = None


class RefundPreviewOut(BaseModel):
    booking_id: uuid.UUID
    total_paid: Decimal
    refund_percentage: int
    refund_amount: Decimal
    currency: str = "INR"
    hours_before_event: float
    applied_rule: str
    refund_mode: Literal["policy", "full"]


class AdminCancelBookingRequest(BaseModel):
    refund_mode: Literal["policy", "full"] = "policy"
    requested_at: datetime | None = None
    reason: str | None = Field(default="cancelled_by_admin", max_length=255)


class BulkCancelRequest(BaseModel):
    reason: str | None = Field(default="event_cancelled_by_admin", max_length=255)


class BulkCancelResponse(BaseModel):
    event_id: uuid.UUID
    cancelled_count: int
    tickets_restored: int
    refunds_initiated_count: int
    total_refund_amount: Decimal
    currency: str = "INR"
