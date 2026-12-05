"""Theatre schema and service tests."""

from datetime import UTC, datetime, timedelta
import unittest

from pydantic import ValidationError
from sqlalchemy import select, text

from app.core.db import SessionLocal, engine
from app.core.exceptions import ConflictError, NotFoundError
from app.models.booking import Booking, BookingStatus
from app.models.booking_seat import BookingSeat
from app.models.seat import Seat
from app.models.show import Show
from app.models.theatre import Theatre
from app.schemas.theatre import LayoutRow, TheatreCreate, TheatreUpdate
from app.services import theatre_service


def _db_available() -> bool:
    """Return True if PostgreSQL is reachable and migrated."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM theatres LIMIT 1"))
        return True
    except Exception:
        return False


class TheatreSchemaTests(unittest.TestCase):
    """Pure Pydantic validation tests for theatre payloads."""

    def test_create_payload_trims_and_validates(self) -> None:
        payload = TheatreCreate(
            name="  IMAX Screen 1  ",
            layout=[LayoutRow(row=" A ", seats=10), LayoutRow(row="B", seats=12)],
        )
        self.assertEqual(payload.name, "IMAX Screen 1")
        self.assertEqual(payload.layout[0].row, "A")
        self.assertEqual(payload.layout[1].seats, 12)

    def test_create_rejects_blank_name(self) -> None:
        with self.assertRaises(ValidationError):
            TheatreCreate(name="   ", layout=[LayoutRow(row="A", seats=5)])

    def test_create_rejects_empty_layout(self) -> None:
        with self.assertRaises(ValidationError):
            TheatreCreate(name="Screen 1", layout=[])

    def test_create_rejects_duplicate_rows_case_insensitive(self) -> None:
        with self.assertRaises(ValidationError):
            TheatreCreate(
                name="Screen 1",
                layout=[LayoutRow(row="A", seats=5), LayoutRow(row="a", seats=6)],
            )

    def test_create_rejects_invalid_row_label_and_seat_bounds(self) -> None:
        with self.assertRaises(ValidationError):
            TheatreCreate(name="Screen 1", layout=[LayoutRow(row="   ", seats=5)])
        with self.assertRaises(ValidationError):
            TheatreCreate(
                name="Screen 1",
                layout=[LayoutRow(row="A" * 11, seats=5)],
            )
        with self.assertRaises(ValidationError):
            TheatreCreate(name="Screen 1", layout=[LayoutRow(row="A", seats=0)])
        with self.assertRaises(ValidationError):
            TheatreCreate(name="Screen 1", layout=[LayoutRow(row="A", seats=51)])
        with self.assertRaises(ValidationError):
            TheatreCreate(
                name="Screen 1",
                layout=[LayoutRow(row=f"R{i}", seats=2) for i in range(51)],
            )

    def test_update_requires_at_least_one_field(self) -> None:
        with self.assertRaises(ValidationError):
            TheatreUpdate()
        self.assertEqual(TheatreUpdate(name="  New  ").name, "New")
        self.assertIsNotNone(TheatreUpdate(layout=[LayoutRow(row="A", seats=4)]).layout)


@unittest.skipUnless(_db_available(), "PostgreSQL test database is not reachable")
class TheatreServiceDBTests(unittest.TestCase):
    """Integration tests against PostgreSQL for theatre_service."""

    @classmethod
    def tearDownClass(cls) -> None:
        engine.dispose()

    def setUp(self) -> None:
        self.db = SessionLocal()
        self._clean_tables()

    def tearDown(self) -> None:
        self.db.rollback()
        self._clean_tables()
        self.db.close()

    def _clean_tables(self) -> None:
        self.db.execute(
            text(
                "TRUNCATE TABLE booking_seats, bookings, shows, seats, theatres "
                "RESTART IDENTITY CASCADE"
            )
        )
        self.db.commit()

    def test_create_list_search_paginate_edit_and_soft_delete(self) -> None:
        t1 = theatre_service.create_theatre(
            self.db,
            TheatreCreate(
                name="IMAX Alpha",
                layout=[LayoutRow(row="A", seats=3), LayoutRow(row="B", seats=4)],
            ),
        )
        t2 = theatre_service.create_theatre(
            self.db,
            TheatreCreate(
                name="Standard Beta",
                layout=[LayoutRow(row="A", seats=5)],
            ),
        )
        t3 = theatre_service.create_theatre(
            self.db,
            TheatreCreate(
                name="IMAX Gamma",
                layout=[LayoutRow(row="AA", seats=2)],
            ),
        )

        # Seats synced in DB
        t1_seats = list(
            self.db.scalars(
                select(Seat)
                .where(Seat.theatre_id == t1.id, Seat.deleted_at.is_(None))
                .order_by(Seat.row_order, Seat.number)
            ).all()
        )
        self.assertEqual(len(t1_seats), 7)
        self.assertEqual(t1_seats[0].row_label, "A")
        self.assertEqual(t1_seats[-1].row_label, "B")

        # Duplicate live name rejected case-insensitively
        with self.assertRaises(ConflictError) as ctx:
            theatre_service.create_theatre(
                self.db,
                TheatreCreate(name="imax alpha", layout=[LayoutRow(row="A", seats=2)]),
            )
        self.assertEqual(ctx.exception.code, "THEATRE_NAME_EXISTS")

        # Search + pagination
        items, total = theatre_service.list_theatres(
            self.db, search="imax", page=1, pagelimit=1
        )
        self.assertEqual(total, 2)
        self.assertEqual([t.id for t in items], [t1.id])

        items_p2, total_p2 = theatre_service.list_theatres(
            self.db, search="imax", page=2, pagelimit=1
        )
        self.assertEqual(total_p2, 2)
        self.assertEqual([t.id for t in items_p2], [t3.id])

        # Edit name + layout
        updated = theatre_service.update_theatre(
            self.db,
            t2.id,
            TheatreUpdate(
                name="Standard Beta 2",
                layout=[LayoutRow(row="VIP", seats=6)],
            ),
        )
        self.assertEqual(updated.name, "Standard Beta 2")
        self.assertEqual(updated.layout, [{"row": "VIP", "seats": 6}])
        live_t2_seats = list(
            self.db.scalars(
                select(Seat).where(Seat.theatre_id == t2.id, Seat.deleted_at.is_(None))
            ).all()
        )
        self.assertEqual(len(live_t2_seats), 6)

        # Upcoming show blocks layout change, allows rename + same layout
        now = datetime.now(UTC)
        show = Show(
            theatre_id=t1.id,
            movie_name="Dune",
            starts_at=now + timedelta(hours=2),
            ends_at=now + timedelta(hours=4),
            published=True,
        )
        self.db.add(show)
        self.db.flush()

        confirmed_booking = Booking(
            show_id=show.id,
            status=BookingStatus.CONFIRMED,
            customer_name="Alice",
            phone="+1234567890",
            confirmed_at=now,
        )
        held_booking = Booking(
            show_id=show.id,
            status=BookingStatus.HELD,
            expires_at=now + timedelta(minutes=5),
        )
        self.db.add_all([confirmed_booking, held_booking])
        self.db.flush()
        self.db.add_all(
            [
                BookingSeat(
                    booking_id=confirmed_booking.id,
                    show_id=show.id,
                    seat_id=t1_seats[0].id,
                    is_active=True,
                ),
                BookingSeat(
                    booking_id=held_booking.id,
                    show_id=show.id,
                    seat_id=t1_seats[1].id,
                    is_active=True,
                ),
            ]
        )
        self.db.commit()

        with self.assertRaises(ConflictError) as layout_err:
            theatre_service.update_theatre(
                self.db,
                t1.id,
                TheatreUpdate(layout=[LayoutRow(row="Z", seats=2)]),
            )
        self.assertEqual(layout_err.exception.code, "THEATRE_HAS_UPCOMING_SHOWS")

        # Same layout + new name succeeds even with upcoming show
        renamed = theatre_service.update_theatre(
            self.db,
            t1.id,
            TheatreUpdate(
                name="IMAX Alpha Prime",
                layout=[LayoutRow(row="A", seats=3), LayoutRow(row="B", seats=4)],
            ),
        )
        self.assertEqual(renamed.name, "IMAX Alpha Prime")

        # Soft delete cascades to seats, shows, and upcoming bookings
        cancelled = theatre_service.delete_theatre(self.db, t1.id)
        self.assertEqual(cancelled, 1)

        with self.assertRaises(NotFoundError):
            theatre_service.get_theatre(self.db, t1.id)

        deleted_t1 = theatre_service.get_theatre(
            self.db, t1.id, view="admin", include_deleted=True
        )
        self.assertIsNotNone(deleted_t1.deleted_at)

        self.db.refresh(confirmed_booking)
        self.db.refresh(held_booking)
        self.assertEqual(confirmed_booking.status, BookingStatus.CANCELLED)
        self.assertEqual(held_booking.status, BookingStatus.RELEASED)

        # Name can be reused after soft delete
        reused = theatre_service.create_theatre(
            self.db,
            TheatreCreate(
                name="IMAX Alpha Prime",
                layout=[LayoutRow(row="A", seats=2)],
            ),
        )
        self.assertNotEqual(reused.id, t1.id)
