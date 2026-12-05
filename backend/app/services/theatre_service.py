"""Theatre and layout service logic."""

from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.booking import Booking, BookingStatus
from app.models.booking_seat import BookingSeat
from app.models.seat import Seat
from app.models.show import Show
from app.models.theatre import Theatre
from app.schemas.theatre import LayoutRow, TheatreCreate, TheatreUpdate


def _serialize_layout(rows: list[LayoutRow]) -> list[dict[str, Any]]:
    """Convert validated LayoutRow schemas to JSONB-storable dicts."""
    return [{"row": row.row, "seats": row.seats} for row in rows]


def _build_seats_for_layout(
    theatre_id: int,
    layout: list[dict[str, Any]],
) -> list[Seat]:
    """Build Seat ORM rows for a normalized theatre layout."""
    seats: list[Seat] = []
    for row_order, row in enumerate(layout):
        for seat_number in range(1, row["seats"] + 1):
            seats.append(
                Seat(
                    theatre_id=theatre_id,
                    row_label=row["row"],
                    row_order=row_order,
                    number=seat_number,
                )
            )
    return seats


def _ensure_unique_live_name(
    db: Session,
    name: str,
    *,
    exclude_id: int | None = None,
) -> None:
    """Raise ConflictError if another live theatre already uses the name."""
    stmt = select(Theatre.id).where(
        Theatre.deleted_at.is_(None),
        func.lower(Theatre.name) == name.lower(),
    )
    if exclude_id is not None:
        stmt = stmt.where(Theatre.id != exclude_id)

    if db.scalar(stmt) is not None:
        raise ConflictError(
            code="THEATRE_NAME_EXISTS",
            message=f"A theatre named '{name}' already exists",
        )


def _escape_ilike(term: str) -> str:
    """Escape SQL LIKE/ILIKE wildcard characters in a search string."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_theatres(
    db: Session,
    *,
    search: str | None = None,
    page: int = 1,
    pagelimit: int = 20,
    view: str = "public",
    include_deleted: bool = False,
) -> tuple[list[Theatre], int]:
    """Return a paginated list of theatres and total matching row count."""
    stmt = select(Theatre)
    if not (view == "admin" and include_deleted):
        stmt = stmt.where(Theatre.deleted_at.is_(None))

    if search is not None:
        cleaned_search = search.strip()
        if cleaned_search:
            pattern = f"%{_escape_ilike(cleaned_search)}%"
            stmt = stmt.where(Theatre.name.ilike(pattern, escape="\\"))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    offset = (page - 1) * pagelimit
    items = list(
        db.scalars(stmt.order_by(Theatre.id.asc()).offset(offset).limit(pagelimit)).all()
    )
    return items, total


def get_theatre(
    db: Session,
    theatre_id: int,
    *,
    view: str = "public",
    include_deleted: bool = False,
) -> Theatre:
    """Fetch a single theatre by id, respecting soft-delete visibility."""
    stmt = select(Theatre).where(Theatre.id == theatre_id)
    if not (view == "admin" and include_deleted):
        stmt = stmt.where(Theatre.deleted_at.is_(None))

    theatre = db.scalar(stmt)
    if theatre is None:
        raise NotFoundError(
            code="THEATRE_NOT_FOUND",
            message=f"Theatre {theatre_id} not found",
        )
    return theatre


def create_theatre(db: Session, payload: TheatreCreate) -> Theatre:
    """Create a live theatre and its Seat rows in one transaction."""
    _ensure_unique_live_name(db, payload.name)
    layout_dicts = _serialize_layout(payload.layout)

    theatre = Theatre(name=payload.name, layout=layout_dicts)
    db.add(theatre)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            code="THEATRE_NAME_EXISTS",
            message=f"A theatre named '{payload.name}' already exists",
        ) from exc

    db.add_all(_build_seats_for_layout(theatre.id, layout_dicts))
    db.commit()
    db.refresh(theatre)
    return theatre


def update_theatre(
    db: Session,
    theatre_id: int,
    payload: TheatreUpdate,
) -> Theatre:
    """Edit a live theatre's name and/or seating layout in one transaction."""
    theatre = db.scalar(
        select(Theatre)
        .where(Theatre.id == theatre_id, Theatre.deleted_at.is_(None))
        .with_for_update()
    )
    if theatre is None:
        raise NotFoundError(
            code="THEATRE_NOT_FOUND",
            message=f"Theatre {theatre_id} not found",
        )

    if payload.name is not None:
        _ensure_unique_live_name(db, payload.name, exclude_id=theatre_id)
        theatre.name = payload.name

    if payload.layout is not None:
        new_layout = _serialize_layout(payload.layout)
        if new_layout != theatre.layout:
            upcoming_count, earliest_start = db.execute(
                select(func.count(Show.id), func.min(Show.starts_at)).where(
                    Show.theatre_id == theatre_id,
                    Show.deleted_at.is_(None),
                    Show.starts_at > func.now(),
                )
            ).one()
            if upcoming_count > 0:
                raise ConflictError(
                    code="THEATRE_HAS_UPCOMING_SHOWS",
                    message=(
                        "Cannot modify layout while the theatre has upcoming shows"
                    ),
                    extra={
                        "upcoming_shows": upcoming_count,
                        "earliest_start": (
                            earliest_start.isoformat() if earliest_start else None
                        ),
                    },
                )

            now_ts = db.scalar(select(func.now()))
            db.execute(
                update(Seat)
                .where(Seat.theatre_id == theatre_id, Seat.deleted_at.is_(None))
                .values(deleted_at=now_ts)
            )
            db.flush()
            db.add_all(_build_seats_for_layout(theatre_id, new_layout))
            theatre.layout = new_layout

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            code="THEATRE_NAME_EXISTS",
            message=f"A theatre named '{payload.name}' already exists",
        ) from exc

    db.refresh(theatre)
    return theatre


def delete_theatre(db: Session, theatre_id: int) -> int:
    """Soft-delete a theatre, its live seats, and its shows, cancelling upcoming bookings."""
    theatre = db.scalar(
        select(Theatre)
        .where(Theatre.id == theatre_id, Theatre.deleted_at.is_(None))
        .with_for_update()
    )
    if theatre is None:
        raise NotFoundError(
            code="THEATRE_NOT_FOUND",
            message=f"Theatre {theatre_id} not found",
        )

    upcoming_show_ids = list(
        db.scalars(
            select(Show.id)
            .where(
                Show.theatre_id == theatre_id,
                Show.deleted_at.is_(None),
                Show.starts_at > func.now(),
            )
            .order_by(Show.id)
            .with_for_update()
        ).all()
    )

    now_ts = db.scalar(select(func.now()))
    cancelled_bookings = 0

    if upcoming_show_ids:
        bookings = list(
            db.scalars(
                select(Booking)
                .where(
                    Booking.show_id.in_(upcoming_show_ids),
                    Booking.status.in_([BookingStatus.HELD, BookingStatus.CONFIRMED]),
                )
                .order_by(Booking.id)
                .with_for_update()
            ).all()
        )
        if bookings:
            booking_ids = [booking.id for booking in bookings]
            for booking in bookings:
                if booking.status == BookingStatus.CONFIRMED:
                    booking.status = BookingStatus.CANCELLED
                    booking.cancelled_at = now_ts
                    cancelled_bookings += 1
                else:
                    booking.status = BookingStatus.RELEASED

            db.execute(
                update(BookingSeat)
                .where(
                    BookingSeat.booking_id.in_(booking_ids),
                    BookingSeat.is_active.is_(True),
                )
                .values(is_active=False)
            )

    theatre.deleted_at = now_ts
    db.execute(
        update(Seat)
        .where(Seat.theatre_id == theatre_id, Seat.deleted_at.is_(None))
        .values(deleted_at=now_ts)
    )
    db.execute(
        update(Show)
        .where(Show.theatre_id == theatre_id, Show.deleted_at.is_(None))
        .values(deleted_at=now_ts)
    )

    db.commit()
    return cancelled_bookings
