"""Pydantic schemas for theatre API requests and responses."""

from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.config import settings

if TYPE_CHECKING:
    from app.models.theatre import Theatre


def _validate_theatre_name(value: str) -> str:
    """Trim and validate a theatre name."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Theatre name cannot be blank")
    if len(cleaned) > 255:
        raise ValueError("Theatre name cannot exceed 255 characters")
    return cleaned


def _validate_layout_rows(rows: list["LayoutRow"]) -> list["LayoutRow"]:
    """Validate layout row count, uniqueness, labels, and seat bounds."""
    if not rows:
        raise ValueError("Layout must contain at least one row")
    if len(rows) > settings.MAX_ROWS:
        raise ValueError(f"Layout cannot exceed {settings.MAX_ROWS} rows")

    seen_labels: set[str] = set()
    for item in rows:
        key = item.row.lower()
        if key in seen_labels:
            raise ValueError(f"Duplicate row label: '{item.row}'")
        seen_labels.add(key)
    return rows


class LayoutRow(BaseModel):
    """Single row definition in a theatre seating layout."""

    row: str
    seats: int = Field(
        ge=1,
        le=settings.MAX_SEATS_PER_ROW,
        description=f"Number of seats in the row (1 to {settings.MAX_SEATS_PER_ROW})",
    )

    @field_validator("row")
    @classmethod
    def validate_row_label(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Row label cannot be blank")
        if len(cleaned) > settings.MAX_LABEL_LENGTH:
            raise ValueError(
                f"Row label cannot exceed {settings.MAX_LABEL_LENGTH} characters"
            )
        return cleaned


class TheatreCreate(BaseModel):
    """Request payload for creating a theatre with its seating layout."""

    name: str
    layout: list[LayoutRow]

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _validate_theatre_name(value)

    @field_validator("layout")
    @classmethod
    def validate_layout(cls, value: list[LayoutRow]) -> list[LayoutRow]:
        return _validate_layout_rows(value)


class TheatreUpdate(BaseModel):
    """Request payload for editing a theatre's name and/or seating layout."""

    name: str | None = None
    layout: list[LayoutRow] | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_theatre_name(value)

    @field_validator("layout")
    @classmethod
    def validate_layout(cls, value: list[LayoutRow] | None) -> list[LayoutRow] | None:
        if value is None:
            return None
        return _validate_layout_rows(value)

    @model_validator(mode="after")
    def validate_non_empty_patch(self) -> "TheatreUpdate":
        if self.name is None and self.layout is None:
            raise ValueError("At least one of 'name' or 'layout' must be provided")
        return self


class TheatreResponse(BaseModel):
    """Public theatre representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    layout: list[LayoutRow]
    seat_count: int
    has_layout: bool
    created_at: datetime

    @classmethod
    def from_theatre(cls, theatre: "Theatre") -> "TheatreResponse":
        """Build a public response model from a Theatre ORM instance."""
        layout_rows = [LayoutRow.model_validate(item) for item in (theatre.layout or [])]
        seat_count = sum(row.seats for row in layout_rows)
        return cls(
            id=theatre.id,
            name=theatre.name,
            layout=layout_rows,
            seat_count=seat_count,
            has_layout=seat_count > 0,
            created_at=theatre.created_at,
        )


class TheatreAdminResponse(TheatreResponse):
    """Admin theatre representation including soft-delete timestamp."""

    deleted_at: datetime | None = None

    @classmethod
    def from_theatre(cls, theatre: "Theatre") -> "TheatreAdminResponse":
        """Build an admin response model from a Theatre ORM instance."""
        base = TheatreResponse.from_theatre(theatre)
        return cls(
            **base.model_dump(),
            deleted_at=theatre.deleted_at,
        )


class TheatreListResponse(BaseModel):
    """Paginated theatre list response."""

    items: list[TheatreAdminResponse | TheatreResponse]
    total: int
    page: int
    pagelimit: int
    total_pages: int


class TheatreDeleteResponse(BaseModel):
    """Response returned after soft-deleting a theatre."""

    cancelled_bookings: int
