"""Seat ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.booking_seat import BookingSeat
    from app.models.theatre import Theatre


class Seat(Base):
    """A seat belonging to a theatre layout."""

    __tablename__ = "seats"
    __table_args__ = (
        Index(
            "uq_seats_theatre_row_order_number_live",
            "theatre_id",
            "row_order",
            "number",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_seats_theatre_lower_row_label_number_live",
            "theatre_id",
            func.lower(text("row_label")),
            "number",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    theatre_id: Mapped[int] = mapped_column(
        ForeignKey("theatres.id", ondelete="RESTRICT"),
        nullable=False,
    )
    row_label: Mapped[str] = mapped_column(String(10), nullable=False)
    row_order: Mapped[int] = mapped_column(Integer, nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    theatre: Mapped["Theatre"] = relationship(back_populates="seats")
    booking_seats: Mapped[list["BookingSeat"]] = relationship(back_populates="seat")

