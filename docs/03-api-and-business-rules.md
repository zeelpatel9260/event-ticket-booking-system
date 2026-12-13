# API Contract & Business Rules

All routes are prefixed with `/api`. Protected endpoints require `Authorization: Bearer <jwt_token>`. Admin endpoints require `role == "admin"`.
All monetary values are strictly in **INR (`₹`)**.

---

## 1. Authentication Endpoints

| Method | Path | Auth | Request Body | Success | Rules / Rejections |
|---|---|---|---|---|---|
| `POST` | `/api/auth/register` | Public | `{ "name", "email", "password" }` | `201 Created` (`UserOut`) | Normalizes `email` to lowercase. Rejects duplicate email (`409`). **Forbids `role` in public payload (`422`)** and always creates `role = "user"`. |
| `POST` | `/api/auth/login` | Public | `{ "email", "password" }` | `200 OK` `{ "access_token", "token_type": "bearer", "user": ... }` | Verifies non-deleted user & password hash. Returns `401` on invalid credentials. |

---

## 2. Event Endpoints

> **Route Ordering Note:** `/api/events/search` must be registered before `/api/events/{event_id}` in FastAPI so `"search"` is never parsed as a UUID.

| Method | Path | Auth | Request / Query | Success | Rules / Rejections |
|---|---|---|---|---|---|
| `POST` | `/api/events` | Admin | `{ "event_code", "name", "venue", "category", "event_datetime", "ticket_price"?, "seats_available"?, "sections"?: [{ "name", "ticket_price", "seats_available" }] }` | `201 Created` (`EventOut` with `sections`, `currency: "INR"`) | Rejects duplicate `event_code` (`409`). If `sections` is provided, rejects duplicate section names within the event (`422`/`409`) and derives `ticket_price = min(section.ticket_price)` and `seats_available = sum(section.seats_available)`. If `sections` is omitted, auto-creates a `"General Admission"` section. |
| `GET` | `/api/events` | Protected | — | `200 OK` (list of upcoming `EventOut` with `sections`) | Returns active (`deleted_at IS NULL`) events where `event_datetime > now()`, ordered by `event_datetime ASC`. |
| `GET` | `/api/events/search` | Protected | Query: `name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price`, `include_past` (default `false`) | `200 OK` (filtered list) | Case-insensitive partial match on `name`/`venue`, exact/case-insensitive on `category`, inclusive date range. Price range matches events with at least one active section in `[min_price, max_price]` (INR). Filters `deleted_at IS NULL`. |
| `PUT` | `/api/events/{id}` | Admin | Event update fields + optional `sections` list | `200 OK` (`EventOut`) | `404` if not found or soft-deleted. `409` if updated `event_code` conflicts with another event, or if removing a section with active confirmed bookings. Recomputes parent `ticket_price` & `seats_available`. |
| `DELETE` | `/api/events/{id}` | Admin | — | `200 OK` `{ "message": "Event deleted", "id": ... }` | **Soft delete only** (`deleted_at = now()` on event & sections). Rejects with **`409 Conflict`** if any confirmed bookings exist (`"Cannot delete event with active bookings. Please cancel all bookings for this event first."`). |

---

## 3. Payment & Razorpay (Test Mode, INR) Endpoints

> **Gateway Flow:** The frontend calls `POST /api/payments/create-order`, launches Razorpay Checkout (Test Mode, `currency: "INR"`) which redirects/routes the user through Razorpay's gateway UI, and on completion calls `POST /api/payments/verify-and-book` (or `callback_url` redirects back to `/payment/callback` which verifies & finalizes the booking).

| Method | Path | Auth | Request Body | Success | Rules / Rejections |
|---|---|---|---|---|---|
| `POST` | `/api/payments/create-order` | Protected | `{ "event_id", "tickets"?: 2, "items"?: [{ "section_id", "tickets": 2 }] }` | `201 Created` `{ "payment_id", "razorpay_order_id", "razorpay_key_id", "amount", "amount_paise", "currency": "INR", "event", "items" }` | Validates upcoming event & section seat availability before creating a Razorpay order in paise (`amount * 100`, `currency = "INR"`). Saves `payments` row (`status = "created"`). |
| `POST` | `/api/payments/verify-and-book` | Protected | `{ "razorpay_order_id", "razorpay_payment_id", "razorpay_signature" }` | `201 Created` (`BookingOut` with `payment` details) | Verifies HMAC-SHA256 signature (`razorpay_order_id\|razorpay_payment_id` with `RAZORPAY_KEY_SECRET`), validates order ownership & `status == "created"`, prevents replay, locks sections (`ORDER BY id FOR UPDATE`), decrements seats, marks payment `"captured"`, and creates confirmed `Booking` + `BookingItem`s. Rejects invalid signature with `400`. |
| `GET` | `/api/payments/me` | Protected | — | `200 OK` (list of `PaymentOut`) | Returns the logged-in user's payment & refund ledger (`razorpay_order_id`, `razorpay_payment_id`, `razorpay_refund_id`, `amount`, `currency: "INR"`, `status`, `refund_amount`, `refunded_at`). |

---

## 4. Booking & Admin Seat/Refund Endpoints

| Method | Path | Auth | Request Body | Success | Rules / Rejections |
|---|---|---|---|---|---|
| `POST` | `/api/events/{id}/book` | Protected | `{ "tickets": 2 }` or `{ "items": [{ "section_id", "tickets": 2 }] }`, plus optional `{ "razorpay_order_id", "razorpay_payment_id", "razorpay_signature" }` | `201 Created` (`BookingOut`) | If Razorpay proof is provided, verifies signature & records captured payment identically to `/api/payments/verify-and-book`. When `REQUIRE_RAZORPAY_FOR_BOOKING=true`, rejects unverified direct bookings with `402 Payment Required`; when `false` (or in non-gateway unit/PDF contract tests), validates seats (`tickets >= 1`, upcoming event, `seats_available >= tickets`) and confirms booking directly. |
| `POST` | `/api/events/{id}/add-seats` | Admin | `{ "seats": 50 }` or `{ "seats": 50, "section_id": "..." }` | `200 OK` (`EventOut`) | `seats` must be a whole integer $\ge 1$. Adds to single default section if `section_id` omitted and 1 section exists; requires `section_id` when multiple sections exist. Recomputes `events.seats_available`. |
| `POST` | `/api/events/{id}/cancel-all-bookings` | Admin | `{ "reason": "..." }` (optional) | `200 OK` (`BulkCancelResponse`) | Single-click admin action: locks event, sections, and all `confirmed` bookings; calls Razorpay Refunds API for each captured payment; stores `razorpay_refund_id`; marks bookings `cancelled` (`refund_status = "initiated"` / `"completed"`); restores seats to sections & event. Returns counts and total refunded INR amount. |
| `GET` | `/api/bookings/me` | Protected | — | `200 OK` (list of `BookingOut` with `event`, `items`, `payment`) | Returns logged-in user's non-deleted bookings ordered by `booked_at DESC`, with section breakdown, INR totals (`₹`), payment ID, and refund status. |
| `POST` | `/api/bookings/{id}/cancel` | Protected | — | `200 OK` (`BookingOut`) | `404` if missing/soft-deleted. `403` if booking belongs to another user. `409` if already cancelled. `400` if event has started (`event_datetime <= now()`). Calls Razorpay Refunds API when linked to a captured payment, stores `razorpay_refund_id`, marks `status = "cancelled"`, sets `refund_status` & `refund_amount`, and restores section & event seats. |

---

## 5. Business Rules Checklist

1. **INR-Only Display & Billing:** All backend amounts and frontend formatting use `INR` / `₹` (`en-IN` formatting, e.g. `₹1,499.00`).
2. **Razorpay Test Mode Only:** Uses `rzp_test_...` keys and `PaymentGateway` abstraction (`RazorpayGateway` in app, `TestPaymentGateway` / mocked client in fast `pytest` suites + dedicated HMAC signature verification tests).
3. **Unique Event Code:** Enforced in `EventService` and via PostgreSQL `UNIQUE (event_code)`.
4. **Whole-Number Ticket Validation:** Strict integer validation (`StrictInt`, rejecting floats/booleans/values `< 1`) so `seats_available` never mutates on invalid input.
5. **No Past Events Bookable:** `event_datetime <= now(UTC)` rejects order creation and booking; UI disables the `Book` button when sold out or started.
6. **Price Snapshot & Auditability:** `booking_items` and `bookings` snapshot INR prices at booking time.
7. **No Double Cancellation:** Cancelling an already-cancelled booking returns `409 Conflict` and never triggers a duplicate Razorpay refund.
8. **Soft Delete + Protected Delete Flow:** No hard deletes; Admin must cancel all active bookings (initiating Razorpay refunds) before soft-deleting an event.
9. **Default Admin Seed:** Admin account is seeded via DB seed script; `admin` role is forbidden on public registration.
