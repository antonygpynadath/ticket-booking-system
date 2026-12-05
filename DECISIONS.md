## Points to Note:

No authentication is required, thus all API endpoints are open to all

## Database decisions

- all theatres has a single screen,
  - thus we have not created a table to keep theatre - screen mapping
  - all theatre layout will be mapped directly to the theatre id, instead of screen id
- new theatre creation and layout CRUD operations needs to be supported
- payment is not considered in the assignment, so all records related to seat type and rate are not kept anywhere

## Layout and show decisions

- Layout update (`PUT /theatres/{id}/layout`) is allowed only if the theatre has no upcoming shows. Otherwise it returns 409.
- Layout delete clears the layout. The theatre is kept but cannot host shows until a new layout is set.
- Seats are retired, never hard-deleted, so past bookings keep their seat labels.
- Shows have an end time (`ends_at`), entered directly by the admin. It must be after `starts_at`.
- Shows in the same theatre cannot overlap. Overlap is checked among live shows (`deleted_at IS NULL`), and a conflict returns 409 `SHOW_OVERLAPS` naming the existing show.
  - This replaces the earlier "no overlap check" decision.

## Theatre CRUD decisions

- Create: `POST /theatres` with name and layout.
- Read: `GET /theatres` and `GET /theatres/{id}`.
- Update: `PATCH /theatres/{id}` can rename the theatre. Names stay unique among live theatres, case-insensitive. Layout changes use `PUT /theatres/{id}/layout`.
- Delete: `DELETE /theatres/{id}` is a soft delete. It is allowed even when the theatre has active shows. Details are kept.
  - Runs in one transaction. The theatre row is locked first, which blocks concurrent show creation and holds.
  - Confirmed bookings on upcoming shows (`starts_at > now()`) become CANCELLED. Holds on those shows become RELEASED.
  - Then the theatre, its seats and all its shows (upcoming and past) get `deleted_at` set.
  - Bookings on shows that have already started are left as they are, because cancelling them would break the "no cancellation after start" rule.
  - Booking history is kept, as with show deletion.
  - A deleted theatre disappears from user and admin lists by default, and its name becomes available again.

## Booking decisions

- No seat limit per booking. The theatre's capacity is the only limit.
- Checkout flow:
  - Seat selection goes to checkout, and checkout creates a temporary hold on the seats.
  - Navigating back to seat selection releases the hold.
  - A hold expires automatically after 5 minutes.
  - Confirm turns the hold into a booking. Only confirmed bookings occupy seats permanently.
- Cancellation is not allowed once the show has started. Holds also cannot be created or confirmed for a started show.

## Admin and show management decisions

- Admin detail on GET endpoints is returned with a query parameter (`view=admin`, chosen over `user=admin` because `user` implies an identity that the API does not have). Public calls without it return only customer-safe fields.
  - The API has no authentication, so this parameter is not access control. Anyone can set it.
- Show publishing:
  - Shows have a `published` boolean, default false.
  - Only published shows are visible to users and bookable by them.
  - Admins see all shows, published or not.
  - Unpublishing stops new holds and blocks confirming existing holds (409 `SHOW_UNPUBLISHED`). Confirmed bookings are not cancelled.
- Show deletion (`DELETE /shows/{id}`) is a soft delete:
  - Runs in one transaction. The show row is locked first, which blocks concurrent holds.
  - Confirmed bookings on the show become CANCELLED and holds become RELEASED. Then the show gets `deleted_at` set.
  - Blocked with 409 `SHOW_STARTED` once the show has started. Otherwise the "no cancellation after start" rule could be bypassed by deleting the show.
  - Booking history is kept. A user's booking lookup still shows these bookings as cancelled, with the show details.
  - A deleted show no longer counts as an upcoming show. Deleting shows is how an admin clears the way for a layout update.

## Soft delete decisions

- The application never issues a hard `DELETE` on any table. Rows are marked instead.
- `theatres`, `seats` and `shows` carry a nullable `deleted_at` timestamp. A row is live when `deleted_at IS NULL`.
  - This replaces the earlier `is_active` flag on seats. Clearing or replacing a layout soft-deletes the old seats.
- `bookings` and `booking_seats` are never deleted. A booking's state is its status (`HELD`, `CONFIRMED`, `CANCELLED`, `EXPIRED`, `RELEASED`).
  - `booking_seats.is_active` stays. It is not a delete marker. It is what the partial unique index on `(show_id, seat_id)` uses to prevent double booking.
- Uniqueness rules apply to live rows only (partial unique indexes `WHERE deleted_at IS NULL`):
  - theatre name
  - `(theatre_id, starts_at)` for shows
  - the seat row and number indexes
- Foreign keys use `RESTRICT`, with no cascade deletes.
- All reads filter out deleted rows by default. Admin reads (`view=admin`) can include them with `include_deleted=true`. Booking history queries join to deleted shows and seats, so labels and show details still show.

## GAPS identified in assignment document

- None open at the moment. The admin and show management questions above are decided.
