import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


class BookingItemRequest(BaseModel):
    section_id: uuid.UUID
    tickets: StrictInt = Field(ge=1)


class BookTicketsRequest(BaseModel):
    tickets: StrictInt | None = Field(default=None, ge=1)
    section_id: uuid.UUID | None = None
    items: list[BookingItemRequest] | None = None

    razorpay_order_id: str | None = None
    razorpay_payment_id: str | None = None
    razorpay_signature: str | None = None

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


class BookingEventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    name: str
    venue: str
    category: str
    event_datetime: datetime
    currency: str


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
    items: list[BookingItemOut] = []
    event: BookingEventSummary | None = None
    payment: BookingPaymentSummary | None = None


class BulkCancelRequest(BaseModel):
    reason: str | None = Field(default="event_cancelled_by_admin", max_length=255)


class BulkCancelResponse(BaseModel):
    event_id: uuid.UUID
    cancelled_count: int
    tickets_restored: int
    refunds_initiated_count: int
    total_refund_amount: Decimal
    currency: str = "INR"
