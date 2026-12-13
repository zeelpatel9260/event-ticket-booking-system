# PostgreSQL (Supabase) Database Schema

## 1. Design Decisions

1. **No Hard Deletes (Soft Delete Everywhere):**
   - Every core table (`users`, `events`, `event_sections`, `bookings`, `booking_items`, `payments`) includes `deleted_at TIMESTAMPTZ NULL`.
   - All application queries filter `deleted_at IS NULL` by default.
   - Deleting an event (`DELETE /api/events/:id`) sets `deleted_at = now()` on the event and its sections instead of executing `DELETE FROM ...`.
2. **INR-Only Pricing (`₹`) & Exact Monetary Math:**
   - All pricing is strictly in **Indian Rupees (`INR`, symbol `₹`)**.
   - `ticket_price`, `unit_price_snapshot`, `subtotal_price`, `total_price`, `amount`, and `refund_amount` use `NUMERIC(10, 2)` (`Decimal` in Python) to prevent floating-point drift.
   - Razorpay operates in paise (`amount_paise = int(amount * 100)`), validated against `currency = 'INR'`.
3. **Multi-Section / Tiered Seating Compatibility:**
   - Events support multiple seating sections (`event_sections`) with independent INR prices and seat counts (e.g., `VIP`, `Lower Bowl`, `General Admission`).
   - If an event is created without explicit sections, the backend auto-creates a single `"General Admission"` section using the event's `ticket_price` and `seats_available`.
   - Parent `events.ticket_price` (minimum section price) and `events.seats_available` (sum of active sections' remaining seats) are maintained atomically in the same transaction so `GET /api/events` and `GET /api/events/search` remain fast and 100% compatible with the assessment specification.
4. **Razorpay Test-Mode Payment & Refund Tracking:**
   - The `payments` table records every Razorpay order (`razorpay_order_id`), captured payment (`razorpay_payment_id`, `razorpay_signature`), and initiated refund (`razorpay_refund_id`, `refund_amount`, `refunded_at`).
   - Bookings link to `payments` via `payment_id` so cancellations (by user or admin bulk-cancel) automatically trigger Razorpay Refunds API in Test Mode and persist refund details.
5. **Timezone-Aware Timestamps:**
   - All date/time columns use `TIMESTAMPTZ` stored in UTC so "upcoming vs. past event" comparisons against `now()` are unambiguous across timezones.
6. **Database-Enforced Invariants:**
   - `CHECK` constraints enforce `seats_available >= 0`, `ticket_price >= 0`, `tickets >= 1`, `currency = 'INR'`, `role IN ('user', 'admin')`, `status IN ('confirmed', 'cancelled')`, and `refund_status IN ('none', 'initiated', 'completed', 'failed')`.
7. **Supabase Auth Independence & Connection Pooling:**
   - We manage `users` directly in the `public` schema with Argon2/bcrypt password hashes and custom JWTs rather than coupling to Supabase's `auth.users`, keeping FastAPI routes portable and testable.
   - Engine uses sync SQLAlchemy 2.0 + `psycopg` v3 with `prepare_threshold=None` so Supavisor/PgBouncer transaction pooling works without `DuplicatePreparedStatement` errors.

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : places
    USERS ||--o{ PAYMENTS : initiates
    EVENTS ||--o{ EVENT_SECTIONS : defines
    EVENTS ||--o{ BOOKINGS : receives
    EVENTS ||--o{ PAYMENTS : billed_for
    PAYMENTS ||--o| BOOKINGS : confirms
    BOOKINGS ||--|{ BOOKING_ITEMS : contains
    EVENT_SECTIONS ||--o{ BOOKING_ITEMS : allocated_from

    USERS {
        uuid id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar role
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    EVENTS {
        uuid id PK
        varchar event_code UK
        varchar name
        varchar venue
        varchar category
        timestamptz event_datetime
        varchar currency
        numeric ticket_price
        integer seats_available
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    EVENT_SECTIONS {
        uuid id PK
        uuid event_id FK
        varchar name
        numeric ticket_price
        integer seats_available
        integer sort_order
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    PAYMENTS {
        uuid id PK
        uuid user_id FK
        uuid event_id FK
        varchar gateway
        varchar currency
        numeric amount
        integer amount_paise
        varchar razorpay_order_id UK
        varchar razorpay_payment_id UK
        varchar razorpay_signature
        varchar razorpay_refund_id UK
        jsonb items_snapshot
        varchar status
        numeric refund_amount
        timestamptz refunded_at
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    BOOKINGS {
        uuid id PK
        uuid user_id FK
        uuid event_id FK
        uuid payment_id FK
        integer tickets
        varchar currency
        numeric total_price
        varchar status
        timestamptz booked_at
        timestamptz cancelled_at
        varchar cancellation_reason
        varchar refund_status
        numeric refund_amount
        timestamptz refund_initiated_at
        timestamptz deleted_at
    }

    BOOKING_ITEMS {
        uuid id PK
        uuid booking_id FK
        uuid section_id FK
        varchar section_name_snapshot
        numeric unit_price_snapshot
        integer tickets
        numeric subtotal_price
        timestamptz deleted_at
    }
```

---

## 3. Table Definitions

### 3.1 `users`

| Column | PostgreSQL Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | Unique user identifier |
| `name` | `VARCHAR(120)` | `NOT NULL` | Display / full name |
| `email` | `VARCHAR(255)` | `NOT NULL UNIQUE` | Lowercased email address |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Hashed password (Argon2 / bcrypt) |
| `role` | `VARCHAR(20)` | `NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin'))` | Public registration always assigns `'user'` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Record creation time |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last update time |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-delete timestamp |

**Admin Seeding:**
- The default `admin` user is created idempotently via `python -m app.db.seed` using environment configuration (`ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`).
- Public registration (`POST /api/auth/register`) forbids `role` in the request payload and unconditionally creates `role = 'user'`.

---

### 3.2 `events`

| Column | PostgreSQL Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | Unique event identifier |
| `event_code` | `VARCHAR(50)` | `NOT NULL UNIQUE` | Unique event code across all events |
| `name` | `VARCHAR(200)` | `NOT NULL` | Event title |
| `venue` | `VARCHAR(200)` | `NOT NULL` | Location / venue |
| `category` | `VARCHAR(50)` | `NOT NULL` | e.g. `concert`, `conference`, `sports`, `theatre` |
| `event_datetime` | `TIMESTAMPTZ` | `NOT NULL` | Scheduled start date and time (UTC) |
| `currency` | `VARCHAR(3)` | `NOT NULL DEFAULT 'INR' CHECK (currency = 'INR')` | INR-only market currency |
| `ticket_price` | `NUMERIC(10, 2)` | `NOT NULL CHECK (ticket_price >= 0)` | Starting (minimum) ticket price in INR across active sections |
| `seats_available` | `INTEGER` | `NOT NULL CHECK (seats_available >= 0)` | Total remaining bookable seats across active sections |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Record creation time |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last update time |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-delete timestamp |

**Indexes on `events`:**
- `uq_events_event_code` (`event_code`)
- `ix_events_active_datetime` (`event_datetime`) `WHERE deleted_at IS NULL`
- `ix_events_active_category` (`category`) `WHERE deleted_at IS NULL`
- `ix_events_active_price` (`ticket_price`) `WHERE deleted_at IS NULL`

---

### 3.3 `event_sections`

| Column | PostgreSQL Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | Unique section identifier |
| `event_id` | `UUID` | `NOT NULL REFERENCES events(id) ON DELETE RESTRICT` | Parent event |
| `name` | `VARCHAR(100)` | `NOT NULL` | Section/tier name (e.g., `VIP`, `Gold`, `General Admission`) |
| `ticket_price` | `NUMERIC(10, 2)` | `NOT NULL CHECK (ticket_price >= 0)` | Price per ticket in INR (`₹`) |
| `seats_available` | `INTEGER` | `NOT NULL CHECK (seats_available >= 0)` | Remaining bookable seats in this section |
| `sort_order` | `INTEGER` | `NOT NULL DEFAULT 0` | Display ordering in UI |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Record creation time |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last update time |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-delete timestamp |

**Constraints & Indexes on `event_sections`:**
- `uq_event_sections_active_name` UNIQUE (`event_id`, `name`) `WHERE deleted_at IS NULL`
- `ix_event_sections_event_price` (`event_id`, `ticket_price`) `WHERE deleted_at IS NULL`

---

### 3.4 `payments`

| Column | PostgreSQL Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | Internal payment record ID |
| `user_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE RESTRICT` | Paying user |
| `event_id` | `UUID` | `NOT NULL REFERENCES events(id) ON DELETE RESTRICT` | Event being paid for |
| `gateway` | `VARCHAR(30)` | `NOT NULL DEFAULT 'razorpay'` | Payment gateway (`razorpay`) |
| `currency` | `VARCHAR(3)` | `NOT NULL DEFAULT 'INR' CHECK (currency = 'INR')` | INR only |
| `amount` | `NUMERIC(10, 2)` | `NOT NULL CHECK (amount >= 0)` | Amount in INR (`₹`) |
| `amount_paise` | `INTEGER` | `NOT NULL CHECK (amount_paise >= 0)` | Exact amount in paise sent to Razorpay |
| `razorpay_order_id` | `VARCHAR(100)` | `NOT NULL UNIQUE` | Razorpay Order ID (`order_...`) |
| `razorpay_payment_id` | `VARCHAR(100)` | `NULL UNIQUE` | Razorpay Payment ID (`pay_...`) captured on verify |
| `razorpay_signature` | `VARCHAR(255)` | `NULL` | Verified HMAC-SHA256 signature |
| `razorpay_refund_id` | `VARCHAR(100)` | `NULL UNIQUE` | Razorpay Refund ID (`rfnd_...`) on cancellation |
| `items_snapshot` | `JSONB` | `NOT NULL` | Expected `[{ "section_id", "tickets", "unit_price" }]` bound to this order |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'created' CHECK (status IN ('created', 'captured', 'failed', 'refund_initiated', 'refunded'))` | Payment lifecycle state |
| `refund_amount` | `NUMERIC(10, 2)` | `NOT NULL DEFAULT 0 CHECK (refund_amount >= 0)` | Refunded amount in INR |
| `refunded_at` | `TIMESTAMPTZ` | `NULL` | Timestamp when refund was initiated/processed |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Order creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last update timestamp |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-delete timestamp |

**Indexes on `payments`:**
- `ix_payments_user_created` (`user_id`, `created_at DESC`) `WHERE deleted_at IS NULL`
- `uq_payments_razorpay_order_id` (`razorpay_order_id`)
- `uq_payments_razorpay_payment_id` (`razorpay_payment_id`)

---

### 3.5 `bookings`

| Column | PostgreSQL Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | Unique booking identifier |
| `user_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE RESTRICT` | User who placed the booking |
| `event_id` | `UUID` | `NOT NULL REFERENCES events(id) ON DELETE RESTRICT` | Target event |
| `payment_id` | `UUID` | `NULL UNIQUE REFERENCES payments(id) ON DELETE RESTRICT` | Linked Razorpay payment record |
| `tickets` | `INTEGER` | `NOT NULL CHECK (tickets >= 1)` | Total tickets across all booking items |
| `currency` | `VARCHAR(3)` | `NOT NULL DEFAULT 'INR' CHECK (currency = 'INR')` | INR only |
| `total_price` | `NUMERIC(10, 2)` | `NOT NULL CHECK (total_price >= 0)` | Sum of `booking_items.subtotal_price` in INR at booking time |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'cancelled'))` | Booking lifecycle status |
| `booked_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Booking creation timestamp |
| `cancelled_at` | `TIMESTAMPTZ` | `NULL` | Timestamp when booking was cancelled |
| `cancellation_reason` | `VARCHAR(255)` | `NULL` | e.g., `'cancelled_by_user'` or `'event_cancelled_by_admin'` |
| `refund_status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'none' CHECK (refund_status IN ('none', 'initiated', 'completed', 'failed'))` | Tracks refund initiation on cancellation |
| `refund_amount` | `NUMERIC(10, 2)` | `NOT NULL DEFAULT 0 CHECK (refund_amount >= 0)` | Refund amount in INR (`total_price` when cancelled) |
| `refund_initiated_at` | `TIMESTAMPTZ` | `NULL` | Timestamp when refund was initiated |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-delete timestamp |

**Indexes on `bookings`:**
- `ix_bookings_user_booked_at` (`user_id`, `booked_at DESC`) `WHERE deleted_at IS NULL`
- `ix_bookings_event_status` (`event_id`, `status`) `WHERE deleted_at IS NULL`

---

### 3.6 `booking_items`

| Column | PostgreSQL Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY DEFAULT gen_random_uuid()` | Unique booking line-item identifier |
| `booking_id` | `UUID` | `NOT NULL REFERENCES bookings(id) ON DELETE RESTRICT` | Parent booking |
| `section_id` | `UUID` | `NOT NULL REFERENCES event_sections(id) ON DELETE RESTRICT` | Target event section |
| `section_name_snapshot` | `VARCHAR(100)` | `NOT NULL` | Section name captured at booking time |
| `unit_price_snapshot` | `NUMERIC(10, 2)` | `NOT NULL CHECK (unit_price_snapshot >= 0)` | Section ticket price in INR captured at booking time |
| `tickets` | `INTEGER` | `NOT NULL CHECK (tickets >= 1)` | Number of tickets booked in this section |
| `subtotal_price` | `NUMERIC(10, 2)` | `NOT NULL CHECK (subtotal_price >= 0)` | `unit_price_snapshot * tickets` |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-delete timestamp |

---

## 4. Transactional Integrity & Concurrency Rules

1. **Razorpay Order Creation (`POST /api/payments/create-order`):**
   - Validate event exists (`deleted_at IS NULL`), is upcoming (`event_datetime > now()`), and all requested sections have `seats_available >= item.tickets`.
   - Compute exact INR `amount` and `amount_paise = int(amount * 100)`.
   - Create a Razorpay order in `INR` via `PaymentGateway.create_order(...)` and persist a `payments` row (`status = 'created'`, `items_snapshot`).
2. **Payment Verification & Booking Confirmation (`POST /api/payments/verify-and-book` / `POST /api/events/:id/book`):**
   - Lock the `payments` row (`FOR UPDATE`, verifying `status == 'created'` and `user_id == current_user.id`), verify HMAC-SHA256 signature (`razorpay_order_id|razorpay_payment_id` with `RAZORPAY_KEY_SECRET`), and ensure `razorpay_payment_id` has not been replayed.
   - Lock `events` (`FOR UPDATE`) and requested `event_sections` sorted deterministically by `id` (`ORDER BY id FOR UPDATE`) to prevent deadlocks.
   - Re-verify `event_datetime > now()` and `seats_available >= tickets` for each section. (If seats ran out while user was paying, initiate an automatic refund or reject cleanly with `409`.)
   - Decrement section seats, recompute `events.seats_available`, mark `payments.status = 'captured'`, and insert `bookings` + `booking_items` inside one transaction.
3. **User Cancelling a Booking (`POST /api/bookings/:id/cancel`):**
   - Lock `bookings` (`FOR UPDATE`), `events` (`FOR UPDATE`), `event_sections` (`ORDER BY id FOR UPDATE`), and linked `payments` (`FOR UPDATE` if present).
   - Verify `booking.user_id == current_user.id`, `booking.status == 'confirmed'`, and `event.event_datetime > now()`.
   - Trigger Razorpay refund (`PaymentGateway.refund_payment(...)`) when `payment_id` is linked, store `razorpay_refund_id`, mark `payments.status = 'refund_initiated'` (or `'refunded'`), mark `bookings.status = 'cancelled'`, set `refund_status = 'initiated'`, `refund_amount = total_price`, `refund_initiated_at = now()`, and restore all section seats + `events.seats_available`.
4. **Admin Bulk-Cancel & Refund (`POST /api/events/:id/cancel-all-bookings`):**
   - Lock `events` (`FOR UPDATE`), `event_sections` (`ORDER BY id FOR UPDATE`), and all `confirmed` bookings (`FOR UPDATE`).
   - For each confirmed booking with a captured Razorpay payment, initiate Razorpay refund and record `razorpay_refund_id` + refund metadata.
   - Mark all confirmed bookings `cancelled` (`cancellation_reason = 'event_cancelled_by_admin'`), restore all tickets to `event_sections` & `events.seats_available`.
5. **Admin Soft-Deleting an Event (`DELETE /api/events/:id`):**
   - Lock `events` (`FOR UPDATE`), verify zero active `confirmed` bookings exist (`409 Conflict` otherwise), and set `deleted_at = now()` on the event and its sections.
