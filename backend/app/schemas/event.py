import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class EventSectionIn(BaseModel):
    id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    ticket_price: Decimal = Field(ge=Decimal("0.00"), max_digits=10, decimal_places=2)
    seats_available: StrictInt = Field(ge=0)
    sort_order: StrictInt = Field(default=0, ge=0)

    @field_validator("name")
    @classmethod
    def strip_section_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Section name cannot be empty.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_section_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class EventSectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None = None
    ticket_price: Decimal
    seats_available: int
    sort_order: int


class CancellationRuleSchema(BaseModel):
    hours_before: StrictInt = Field(ge=0, le=8760)
    refund_percentage: StrictInt = Field(ge=0, le=100)


class CancellationPolicySchema(BaseModel):
    no_refund: bool = False
    rules: list[CancellationRuleSchema] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_rules(self) -> "CancellationPolicySchema":
        if self.no_refund:
            self.rules = []
            return self
        seen_hours: set[int] = set()
        for rule in self.rules:
            if rule.hours_before in seen_hours:
                raise ValueError(
                    f"Duplicate hours_before '{rule.hours_before}' in cancellation policy."
                )
            seen_hours.add(rule.hours_before)
        self.rules = sorted(self.rules, key=lambda r: r.hours_before, reverse=True)
        return self


def default_cancellation_policy() -> dict:
    return {
        "no_refund": False,
        "rules": [{"hours_before": 0, "refund_percentage": 100}],
    }


class EventCreate(BaseModel):
    event_code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=200)
    venue: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=50)
    event_datetime: datetime
    ticket_price: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), max_digits=10, decimal_places=2
    )
    seats_available: StrictInt | None = Field(default=None, ge=0)
    sections: list[EventSectionIn] | None = None
    cancellation_policy: CancellationPolicySchema | None = None
    cancellation_policy: CancellationPolicySchema | None = None

    @field_validator("event_code", "name", "venue", "category")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-space characters.")
        return cleaned

    @model_validator(mode="after")
    def validate_sections_or_base_pricing(self) -> "EventCreate":
        if self.sections is not None:
            if len(self.sections) == 0:
                raise ValueError("At least one seating section is required when sections is set.")
            seen: set[str] = set()
            for sec in self.sections:
                key = sec.name.lower()
                if key in seen:
                    raise ValueError(f"Duplicate section name '{sec.name}' in event.")
                seen.add(key)
        else:
            if self.ticket_price is None or self.seats_available is None:
                raise ValueError(
                    "Provide either 'sections' or both 'ticket_price' and 'seats_available'."
                )
        return self


class EventUpdate(BaseModel):
    event_code: str | None = Field(default=None, min_length=2, max_length=50)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    venue: str | None = Field(default=None, min_length=2, max_length=200)
    category: str | None = Field(default=None, min_length=2, max_length=50)
    event_datetime: datetime | None = None
    ticket_price: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), max_digits=10, decimal_places=2
    )
    seats_available: StrictInt | None = Field(default=None, ge=0)
    sections: list[EventSectionIn] | None = None
    cancellation_policy: CancellationPolicySchema | None = None

    @field_validator("event_code", "name", "venue", "category")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-space characters.")
        return cleaned

    @model_validator(mode="after")
    def validate_sections_uniqueness(self) -> "EventUpdate":
        if self.sections is not None:
            if len(self.sections) == 0:
                raise ValueError("sections cannot be an empty list.")
            seen: set[str] = set()
            for sec in self.sections:
                key = sec.name.lower()
                if key in seen:
                    raise ValueError(f"Duplicate section name '{sec.name}' in event.")
                seen.add(key)
        return self


class AddSeatsRequest(BaseModel):
    seats: StrictInt = Field(ge=1)
    section_id: uuid.UUID | None = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    name: str
    venue: str
    category: str
    event_datetime: datetime
    currency: str
    ticket_price: Decimal
    seats_available: int
    is_booking_paused: bool = False
    deleted_at: datetime | None = None
    cancellation_policy: CancellationPolicySchema = Field(
        default_factory=lambda: CancellationPolicySchema(**default_cancellation_policy())
    )
    sections: list[EventSectionOut] = []
    created_at: datetime
    updated_at: datetime
