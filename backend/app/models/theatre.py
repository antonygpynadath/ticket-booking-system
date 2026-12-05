"""Theatre ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.seat import Seat
    from app.models.show import Show


class Theatre(Base):
    """A cinema theatre with soft-delete support."""

    __tablename__ = "theatres"
    __table_args__ = (
        CheckConstraint(
            "jsonb_typeof(layout) = 'array'",
            name="layout_is_array",
        ),
        Index(
            "uq_theatres_lower_name_live",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    layout: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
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

    seats: Mapped[list["Seat"]] = relationship(back_populates="theatre")
    shows: Mapped[list["Show"]] = relationship(back_populates="theatre")

