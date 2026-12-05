"""Show ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.booking_seat import BookingSeat
    from app.models.theatre import Theatre


class Show(Base):
    """A scheduled movie show in a theatre."""

    __tablename__ = "shows"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ends_at_after_starts_at"),
        ExcludeConstraint(
            (text("theatre_id"), "="),
            (text("tstzrange(starts_at, ends_at)"), "&&"),
            using="gist",
            where=text("deleted_at IS NULL"),
            name="excl_shows_no_overlap_live",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    theatre_id: Mapped[int] = mapped_column(
        ForeignKey("theatres.id", ondelete="RESTRICT"),
        nullable=False,
    )
    movie_name: Mapped[str] = mapped_column(String(255), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    published: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    theatre: Mapped["Theatre"] = relationship(back_populates="shows")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="show")
    booking_seats: Mapped[list["BookingSeat"]] = relationship(back_populates="show")

