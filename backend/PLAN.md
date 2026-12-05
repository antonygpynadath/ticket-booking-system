# Backend Plan v3 (FastAPI + PostgreSQL)

## Decisions

All decisions are in [DECISIONS.md](../DECISIONS.md). This plan implements them. Defaults chosen where the decisions were silent:

- Admin-triggered cancellation (show or theatre delete) sets confirmed bookings to `CANCELLED` and holds to `RELEASED`.
- `DELETE /shows/{id}` and `DELETE /theatres/{id}` return 200 with `{"cancelled_bookings": n}` so the admin UI can confirm the count.
- Publishing a show is blocked once it has started (409 `SHOW_STARTED`).

## Folder layout

`backend/app/{main.py, core/, models/, schemas/, api/routers/{theatres,shows,bookings}.py, services/{theatre_service,show_service,booking_service,hold_expiry}.py, seed/}`, plus `migrations/`, `tests/`, `Dockerfile`, `entrypoint.sh`, `.env.example`. `backend/main.py` moves to `app/main.py`, with `[tool.fastapi] entrypoint = "app.main:app"`.

Layering is routers -> services -> models. Stack: SQLAlchemy 2.0 sync + psycopg, plain `def` endpoints, Alembic, pydantic-settings.

## Soft delete and visibility

- Nothing is hard-deleted. The app never issues a `DELETE` statement on any table.
- `theatres`, `seats` and `shows` have a nullable `deleted_at`. A row is live when it is null.
- Bookings and `booking_seats` are never deleted. Their state is their status.
- Public reads show live rows only. Shows also need `published = true`.
- `?view=admin` on GET endpoints adds admin detail and shows drafts. It is not access control, since the API has no auth.
- `?include_deleted=true` works only with `view=admin`.

## Data model

- `theatres(id, name, created_at, deleted_at)`
  - Unique index on `lower(name)` WHERE `deleted_at IS NULL`.
  - `has_layout` means at least one live seat exists.
- `seats(id, theatre_id FK RESTRICT, row_label, row_order, number, deleted_at)`
  - Partial unique indexes WHERE `deleted_at IS NULL`:
    - `(theatre_id, row_order, number)`
    - `(theatre_id, lower(row_label), number)`
  - The service enforces that a label maps to exactly one `row_order`.
  - Layout replace or clear sets `deleted_at` on the old seats. Old bookings keep their seat labels.
- `shows(id, theatre_id FK RESTRICT, movie_name, starts_at timestamptz, ends_at timestamptz, published bool default false, created_at, deleted_at)`
  - `CHECK (ends_at > starts_at)`.
  - Exclusion constraint so overlaps are impossible even under concurrency: `EXCLUDE USING gist (theatre_id WITH =, tstzrange(starts_at, ends_at) WITH &&) WHERE (deleted_at IS NULL)`. This needs the `btree_gist` extension, created in the initial migration. Its violation maps to 409 `SHOW_OVERLAPS`.
  - The API takes timezone-aware ISO datetimes. The frontend converts browser-local time with an offset.
- `bookings(id uuid, show_id FK RESTRICT, status, customer_name null, phone null, expires_at null, created_at, confirmed_at, cancelled_at)`
  - Status is one of `HELD`, `CONFIRMED`, `CANCELLED`, `EXPIRED`, `RELEASED`.
  - A check constraint requires name and phone when `CONFIRMED`.
  - Indexes: `phone`, and `(expires_at)` WHERE `status='HELD'`.
- `booking_seats(id, booking_id FK RESTRICT, show_id FK RESTRICT, seat_id FK RESTRICT, is_active bool)`
  - `show_id` is denormalised so the unique index can live on this table.
  - Partial unique `(show_id, seat_id)` WHERE `is_active`. This is the concurrency guarantee.
  - `is_active` is true only while the parent booking is HELD or CONFIRMED. Every transition out of those states sets it to false in the same transaction.
- All time comparisons use Postgres `now()`, never the app clock.

## Lock order

Every transaction takes locks in this order, which avoids deadlocks:

theatre -> show -> booking -> booking_seats (seats in ascending `seat_id`)

- Show creation, layout changes, renames and theatre deletes lock the theatre.
- Holds lock the show `FOR SHARE`. Show and theatre deletes lock `FOR UPDATE`, so they wait for in-flight holds to commit.

## Booking lifecycle

```mermaid
stateDiagram-v2
    [*] --> HELD: POST_bookings
    HELD --> CONFIRMED: confirm_before_expiry
    HELD --> RELEASED: user_goes_back
    HELD --> EXPIRED: 5min_elapsed
    HELD --> RELEASED: show_or_theatre_deleted
    CONFIRMED --> CANCELLED: user_cancel_before_start
    CONFIRMED --> CANCELLED: show_or_theatre_deleted
```

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant DB
    UI->>API: GET shows seats
    UI->>API: POST bookings with show_id and seat_ids
    API->>DB: lazy expire stale holds, insert booking_seats ON CONFLICT DO NOTHING
    API-->>UI: 201 booking id, expires_at, seconds_remaining
    alt user confirms
        UI->>API: POST bookings id confirm with name and phone
        API-->>UI: 200 CONFIRMED
    else user goes back or closes tab
        UI->>API: POST bookings id release
    else timeout
        API->>DB: sweeper or lazy expiry frees seats
    end
```

## Shows

- `POST /shows` body `{theatre_id, movie_name, starts_at, ends_at}`
  - Creates the show with `published=false`.
  - Locks the theatre `FOR UPDATE`. This serialises show creation per theatre, and blocks layout changes, renames and theatre deletes while it runs.
  - Overlap check: any live show of the theatre with `starts_at < new.ends_at AND ends_at > new.starts_at` returns 409 `SHOW_OVERLAPS`, naming the existing show and its times. The exclusion constraint is the backstop.
  - Errors: 404 if the theatre is missing or deleted, 409 `THEATRE_HAS_NO_LAYOUT`, 422 for a past `starts_at`, `ends_at <= starts_at`, or a blank movie name, 409 `SHOW_OVERLAPS`.
  - Times are not editable in this plan. Changing them would need the same overlap check.
- `PATCH /shows/{id}` body `{published: bool}`
  - Locks the show `FOR UPDATE`.
  - Publishing a started show returns 409 `SHOW_STARTED`. Unpublishing is always allowed.
  - Only the publish flag can be changed through this endpoint.
- `GET /theatres/{id}/shows` and `GET /shows/{id}`
  - Public: live and published shows, upcoming only by default, `include_past=true` to include past shows.
  - `view=admin`: includes drafts and `include_deleted=true`.
- `DELETE /shows/{id}`, soft delete, one transaction:
  1. Lock the show `FOR UPDATE`.
  2. 409 `SHOW_STARTED` if `starts_at <= now()`. This keeps the no-cancellation-after-start rule intact.
  3. Set HELD bookings to RELEASED and CONFIRMED bookings to CANCELLED. Set their `booking_seats.is_active=false`. Set `cancelled_at` where relevant.
  4. Set `deleted_at` on the show.
  5. Return 200 with `{"cancelled_bookings": n}`.
  - History stays. A deleted show drops out of upcoming shows, which unblocks layout changes.

## Theatre and layout

- `POST /theatres` body `{name, layout: [{row, seats}]}` returns 201.
  - Name must be unique among live theatres, case-insensitive, otherwise 409.
  - Layout created in the same transaction. List order is display order, stored as `row_order`.
- `GET /theatres` returns live theatres with id, name, seat count and `has_layout`. Admin view adds `deleted_at`, and `include_deleted=true` adds deleted theatres.
- `GET /theatres/{id}` returns live layout rows in `row_order`.
- `PATCH /theatres/{id}` body `{name}` renames the theatre. Locks the theatre `FOR UPDATE`. Name must be unique among live theatres, otherwise 409.
- `PUT /theatres/{id}/layout` body `{layout: [...]}`:
  1. Lock the theatre `FOR UPDATE`.
  2. If any live show with `starts_at > now()` exists, published or not, return 409 `THEATRE_HAS_UPCOMING_SHOWS` with the count and the earliest start.
  3. Validate the layout.
  4. Soft-delete the live seats and insert the new ones. Past bookings keep their old seats and labels.
  5. One transaction. Returns the new layout.
- `DELETE /theatres/{id}/layout` has the same lock and guard, soft-deletes the seats, and returns 204. Afterwards `has_layout=false`, `POST /shows` returns 409 `THEATRE_HAS_NO_LAYOUT`, and `PUT` restores a layout.
- `DELETE /theatres/{id}`, soft delete, allowed even with active shows, one transaction:
  1. Lock the theatre `FOR UPDATE`. This blocks show creation, layout changes and renames.
  2. Lock its live shows with `starts_at > now()` `FOR UPDATE`.
  3. Cancel bookings on those upcoming shows the same way as show delete: HELD to RELEASED, CONFIRMED to CANCELLED, `booking_seats.is_active=false`.
  4. Set `deleted_at` on the theatre, its live seats, and all its live shows, upcoming and past.
  5. Bookings on shows that have already started are left as they are. Cancelling them would break the no-cancellation-after-start rule. They remain as history.
  6. Return 200 with `{"cancelled_bookings": n}`. The name becomes free for reuse.
- Shared layout validation (422 with clear messages):
  - empty layout
  - blank row label, or label longer than 10 characters
  - duplicate row labels, case-insensitive
  - seats per row below 1 or above 50
  - row count above 50
- `theatre_service` exposes `create_theatre_with_layout`, `rename_theatre`, `delete_theatre`, `replace_layout` and `clear_layout`. The seed script uses `create_theatre_with_layout`.

## Booking: hold, confirm, release, cancel

### Hold (`POST /bookings`, body `{show_id, seat_ids}`)

Name and phone are not needed yet. They are collected at checkout and sent on confirm.

One transaction:

1. Lock the show `FOR SHARE`. It must be live and published, otherwise 404. A show that has started returns 409 `SHOW_STARTED`. The lock also blocks a concurrent show or theatre delete.
2. Validate the seat ids:
   - not empty
   - no duplicates
   - every id is a live seat of the show's theatre
   - violations return 422 with the offending ids
3. Lazily expire stale holds on exactly these seats. Select the affected `booking_seats` ordered by `seat_id` `FOR UPDATE`. Mark their bookings EXPIRED and set `is_active=false` where the booking is HELD and `expires_at <= now()`.
4. Insert the booking row (HELD), then one `booking_seats` row per seat in sorted `seat_id` order: `INSERT ... ON CONFLICT (show_id, seat_id) WHERE is_active DO NOTHING RETURNING seat_id`.
   - Sorted order prevents deadlocks between overlapping multi-seat requests.
   - If fewer rows come back than requested, roll back. This is all-or-nothing.
   - Return 409 `SEATS_UNAVAILABLE` with the labels of the missing seats.
   - On SQLSTATE 40P01 (deadlock), retry once.
5. Set `expires_at = least(now() + HOLD_SECONDS, shows.starts_at)`. A hold can never outlive the show start.
6. Return 201 with the booking id, seat labels, `expires_at` and `seconds_remaining`. The UI counts down from `seconds_remaining`, not from the client clock.

No seat limit is enforced. Capacity (at most 50 rows x 50 seats) is the natural cap.

### Confirm (`POST /bookings/{id}/confirm`, body `{customer_name, phone}`)

- Validation (422):
  - name trimmed, 1 to 100 characters
  - phone normalised by stripping spaces, dashes and brackets, then matching `^\+?\d{7,15}$`
- Single conditional update: `UPDATE bookings SET status='CONFIRMED', customer_name, phone, confirmed_at=now(), expires_at=NULL WHERE id=:id AND status='HELD' AND expires_at > now() AND <show is live and published>`.
  - `expires_at` is capped at `starts_at`, so a live hold implies the show has not started.
  - If the show was unpublished after the hold was made, return 409 `SHOW_UNPUBLISHED`. The hold is released when it expires.
- If no row is updated, load the booking and return:
  - 404 if missing
  - 409 `HOLD_EXPIRED` if HELD past expiry (also mark it EXPIRED and free the seats)
  - 409 `HOLD_EXPIRED` for EXPIRED or RELEASED
  - 409 `ALREADY_CONFIRMED` if already confirmed. A retry from a double click returns the same booking.
- The sweeper and confirm use disjoint predicates (`expires_at <= now()` against `expires_at > now()`), so they cannot both win.

### Release (`POST /bookings/{id}/release`)

- Called when the user navigates back from checkout. It is a POST so the frontend can use `navigator.sendBeacon` on tab close or `pagehide`.
- HELD becomes RELEASED and the seats are freed.
- Already RELEASED or EXPIRED returns 200 (idempotent). CONFIRMED returns 409 `NOT_A_HOLD`, since a confirmed booking must be cancelled.
- Allowed even after the show starts. It only frees a hold.

### Cancel (`DELETE /bookings/{id}`)

- The booking row is locked `FOR UPDATE`, then:
  - 404 if missing.
  - 409 `NOT_CONFIRMED` if HELD, with the message "release the hold instead".
  - 409 `ALREADY_CANCELLED` on a double cancel.
  - 409 `SHOW_STARTED` if `shows.starts_at <= now()`, with the message "Bookings can't be cancelled after the show has started".
  - Otherwise CANCELLED, `booking_seats.is_active=false`, `cancelled_at=now()`. The seats become available again immediately.

### Expiry sweeper (`hold_expiry`)

- A background thread started in the app lifespan runs every `SWEEP_INTERVAL_SECONDS` (15 s).
- One transaction per pass: select `bookings WHERE status='HELD' AND expires_at <= now() FOR UPDATE SKIP LOCKED`. Mark them EXPIRED and set their `booking_seats.is_active=false`.
- Idempotent and safe with multiple workers.
- Cleanup only. Correctness never depends on it, because the hold step does lazy expiry and the seat map ignores expired holds.

## Reads

- `GET /shows/{id}/seats`
  - Each seat is `AVAILABLE`, `HELD` or `BOOKED`. A seat is HELD only if its active booking is HELD with `expires_at > now()`.
  - Seats are ordered by `(row_order, number)` and labelled `row_label + number`.
  - Response also carries `show`, `bookable` (false once started) and `server_time`.
  - For started shows it includes soft-deleted seats referenced by that show's bookings, so history still renders.
  - Public: live, published shows only. Admin view adds the booking id, booking status, customer name and phone for each seat, and `include_deleted=true`.
- `GET /bookings/{id}` returns the booking, its seats, `status` and `seconds_remaining`. The checkout page can restore itself after a refresh from the id in `sessionStorage`. Admin view adds customer name, phone, `expires_at` and timestamps.
- `GET /bookings?phone=` normalises the phone and returns CONFIRMED and CANCELLED bookings, newest first.
  - HELD, EXPIRED and RELEASED are checkout-internal and not listed publicly.
  - Each item has movie, theatre, `starts_at`, seat labels, status, `can_cancel` (CONFIRMED and show not started), and flags `show_deleted` and `theatre_deleted`. History stays visible after deletion.
- `GET /bookings?view=admin&show_id=&status=&phone=&from=&to=` lists all statuses with customer details, for the admin screen.

## Error contract

All errors use `{"detail": {"code": "SEATS_UNAVAILABLE", "message": "...", "seats": ["A3", "A4"]}}`. 404 is for missing or hidden resources (including unpublished or deleted rows for public callers). 409 is for state conflicts. 422 is for validation.

## Config (`.env.example`)

`DATABASE_URL`, `HOLD_SECONDS=300`, `SWEEP_INTERVAL_SECONDS=15`, `MAX_ROWS=50`, `MAX_SEATS_PER_ROW=50`, `MAX_LABEL_LENGTH=10`, `PORT=8080`.

## Startup, seed and Docker (backend part)

- `entrypoint.sh` waits for the DB (retry loop), runs `alembic upgrade head`, runs the seed, then `fastapi run --port 8080`.
- The seed is idempotent. It skips theatres whose live name already exists. It creates at least 2 theatres with different layouts (for example A to J x 10, and a smaller one with labels such as "AA" and "Balcony").
- Seeded shows are `published=true`, use `starts_at` and `ends_at` relative to the current time, and never overlap within a theatre. The app works immediately and never goes stale.
- Still required by TASK.md, tracked outside this plan:
  - `frontend/Dockerfile`
  - root `docker-compose.yml` with db healthcheck and `depends_on: service_healthy`
  - README URLs (`http://localhost:5173`, `http://localhost:8080`)

## Frontend contract notes (for the later frontend plan)

- Checkout creates the hold (`POST /bookings`), stores the id in `sessionStorage`, and shows a countdown from `seconds_remaining`.
- Back button, route change and `pagehide` call `POST /bookings/{id}/release`, using `sendBeacon` or `fetch` with `keepalive`.
- When the countdown reaches 0, show a message and return to seat selection, refetching the seat map.
- Poll or refetch the seat map periodically for concurrent users.
- Admin screens use `view=admin`. They include a publish toggle, show delete and theatre delete with the cancelled-booking count shown in the confirmation.

## Edge cases covered

- Hold:
  - seat held or booked by someone else (409 with labels)
  - expired hold on the same seat becomes available (lazy)
  - empty selection
  - duplicate, unknown, deleted or wrong-theatre seat (422)
  - show started (409)
  - unpublished or deleted show (404)
  - concurrent identical or overlapping multi-seat requests (exactly one wins, no partial holds, no deadlock)
  - hold racing a show delete or a theatre delete (hold waits, or fails cleanly with 404 or 409)
- Confirm:
  - after expiry
  - after release
  - double confirm
  - invalid name or phone
  - confirm on an unpublished show returns 409 `SHOW_UNPUBLISHED`
- Release:
  - idempotent
  - on a confirmed booking (409)
- Cancel:
  - after the show starts (409)
  - double cancel
  - cancelling a hold (409)
  - unknown id
- Show and theatre delete:
  - cancels active bookings and returns the count
  - blocked for a started show (show delete)
  - started-show bookings left as history (theatre delete)
  - a deleted name can be reused
  - deleted rows are hidden from public reads and visible to admin with `include_deleted=true`
- Publishing:
  - unpublished show hidden from users and not bookable
  - unpublish stops new holds, blocks confirming existing holds, and keeps confirmed bookings
  - publishing a started show is blocked
- Shows:
  - overlapping show in the same theatre (409 `SHOW_OVERLAPS`), including a show that starts inside another show
  - back-to-back shows (end equals next start) are allowed
  - `ends_at` at or before `starts_at` (422)
  - shows in different theatres never conflict
  - concurrent creates of overlapping shows (exactly one wins)
- Layout and theatre:
  - layout change or clear blocked by upcoming shows, including drafts
  - show creation without a layout
  - show creation racing a layout change or theatre delete
  - rename to a live name (409), rename to a deleted name (allowed)
- Lookup: phone normalisation, unknown phone returns an empty list, deleted-show bookings still listed as history.

## Tests (real PostgreSQL)

- `test_theatre_service`: layout validation, replace and clear, blocked by upcoming shows, past bookings keep labels, rename, soft delete with cancellations, name reuse.
- `test_show_service`: create unpublished, publish and unpublish, publishing a started show, soft delete with cancellations, delete blocked after start, overlap rejected, back-to-back allowed, overlap allowed again after soft delete, `ends_at <= starts_at` rejected.
- `test_booking_service`:
  - hold, confirm, release, cancel happy paths
  - lazy expiry (set `expires_at` into the past in the DB)
  - confirm after expiry
  - cancel after show start (set `starts_at` into the past)
  - hold capped at show start
  - no seat limit (book 100 seats)
  - phone normalisation
- `test_concurrency` (threads, separate connections):
  - N clients race for the same seat, exactly one 201
  - overlapping multi-seat sets, no partial holds and no deadlock errors
  - confirm races the sweeper
  - release then re-hold
  - show delete races a hold
  - theatre delete races show creation
- `test_api`: status codes and error codes for every endpoint above, `view=admin` and `include_deleted` behaviour, and public visibility rules.

## Build order

1. Dependencies, config, DB session, error handling.
2. ORM models and initial Alembic migration (soft-delete columns, published flag, `ends_at` with check and exclusion constraint, `btree_gist` extension, partial indexes).
3. `theatre_service` (create, rename, delete, replace, clear).
4. `show_service` (create, publish, delete, list).
5. `booking_service` (hold, confirm, release, cancel, lookup) and `hold_expiry`.
6. Schemas, routers, `view=admin` handling, `app/main.py` (lifespan sweeper, error handlers).
7. Seed (published shows), `entrypoint.sh`, Dockerfile.
8. Tests.
