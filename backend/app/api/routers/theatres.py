"""Theatre and layout API routes."""

import math
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.theatre import Theatre
from app.schemas.theatre import (
    TheatreAdminResponse,
    TheatreCreate,
    TheatreDeleteResponse,
    TheatreListResponse,
    TheatreResponse,
    TheatreUpdate,
)
from app.services import theatre_service

router = APIRouter(prefix="/theatres", tags=["theatres"])


def _serialize_theatre(
    theatre: Theatre,
    view: Literal["public", "admin"],
) -> TheatreAdminResponse | TheatreResponse:
    """Serialize a Theatre ORM model according to the requested view."""
    if view == "admin":
        return TheatreAdminResponse.from_theatre(theatre)
    return TheatreResponse.from_theatre(theatre)


@router.get("", response_model=TheatreListResponse)
def list_theatres(
    search: str | None = Query(default=None, description="Search theatres by name"),
    page: int = Query(default=1, ge=1, description="1-based page number"),
    pagelimit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of theatres per page",
    ),
    view: Literal["public", "admin"] = Query(default="public"),
    include_deleted: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> TheatreListResponse:
    """List theatres with optional name search, pagination, and admin visibility."""
    items, total = theatre_service.list_theatres(
        db,
        search=search,
        page=page,
        pagelimit=pagelimit,
        view=view,
        include_deleted=include_deleted,
    )
    total_pages = math.ceil(total / pagelimit) if total > 0 else 0
    return TheatreListResponse(
        items=[_serialize_theatre(theatre, view) for theatre in items],
        total=total,
        page=page,
        pagelimit=pagelimit,
        total_pages=total_pages,
    )


@router.get("/{theatre_id}", response_model=TheatreAdminResponse | TheatreResponse)
def get_theatre(
    theatre_id: int,
    view: Literal["public", "admin"] = Query(default="public"),
    include_deleted: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> TheatreAdminResponse | TheatreResponse:
    """Get a single theatre and its layout by id."""
    theatre = theatre_service.get_theatre(
        db,
        theatre_id,
        view=view,
        include_deleted=include_deleted,
    )
    return _serialize_theatre(theatre, view)


@router.post(
    "",
    response_model=TheatreResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_theatre(
    payload: TheatreCreate,
    db: Session = Depends(get_db),
) -> TheatreResponse:
    """Create a theatre along with its seating layout."""
    theatre = theatre_service.create_theatre(db, payload)
    return TheatreResponse.from_theatre(theatre)


@router.patch("/{theatre_id}", response_model=TheatreResponse)
def edit_theatre(
    theatre_id: int,
    payload: TheatreUpdate,
    db: Session = Depends(get_db),
) -> TheatreResponse:
    """Update a theatre's name and/or seating layout."""
    theatre = theatre_service.update_theatre(db, theatre_id, payload)
    return TheatreResponse.from_theatre(theatre)


@router.delete("/{theatre_id}", response_model=TheatreDeleteResponse)
def delete_theatre(
    theatre_id: int,
    db: Session = Depends(get_db),
) -> TheatreDeleteResponse:
    """Soft-delete a theatre and cascade-cancel upcoming bookings."""
    cancelled_bookings = theatre_service.delete_theatre(db, theatre_id)
    return TheatreDeleteResponse(cancelled_bookings=cancelled_bookings)
