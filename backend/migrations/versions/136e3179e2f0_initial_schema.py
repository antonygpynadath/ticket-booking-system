"""initial schema

Revision ID: 136e3179e2f0
Revises: 
Create Date: 2026-12-05 11:58:04.206928

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '136e3179e2f0'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "theatres",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_theatres"),
    )
    op.create_index(
        "uq_theatres_lower_name_live",
        "theatres",
        [sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "seats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("theatre_id", sa.Integer(), nullable=False),
        sa.Column("row_label", sa.String(length=10), nullable=False),
        sa.Column("row_order", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["theatre_id"],
            ["theatres.id"],
            name="fk_seats_theatre_id_theatres",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_seats"),
    )
    op.create_index(
        "uq_seats_theatre_row_order_number_live",
        "seats",
        ["theatre_id", "row_order", "number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_seats_theatre_lower_row_label_number_live",
        "seats",
        ["theatre_id", sa.text("lower(row_label)"), "number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "shows",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("theatre_id", sa.Integer(), nullable=False),
        sa.Column("movie_name", sa.String(length=255), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "published",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "ends_at > starts_at",
            name="ends_at_after_starts_at",
        ),
        postgresql.ExcludeConstraint(
            (sa.text("theatre_id"), "="),
            (sa.text("tstzrange(starts_at, ends_at)"), "&&"),
            using="gist",
            where=sa.text("deleted_at IS NULL"),
            name="excl_shows_no_overlap_live",
        ),
        sa.ForeignKeyConstraint(
            ["theatre_id"],
            ["theatres.id"],
            name="fk_shows_theatre_id_theatres",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_shows"),
    )

    op.create_table(
        "bookings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("show_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("customer_name", sa.String(length=100), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('HELD', 'CONFIRMED', 'CANCELLED', 'EXPIRED', 'RELEASED')",
            name="valid_status",
        ),
        sa.CheckConstraint(
            "status != 'CONFIRMED' OR (customer_name IS NOT NULL AND phone IS NOT NULL)",
            name="confirmed_requires_customer_details",
        ),
        sa.ForeignKeyConstraint(
            ["show_id"],
            ["shows.id"],
            name="fk_bookings_show_id_shows",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
    )
    op.create_index("ix_bookings_phone", "bookings", ["phone"], unique=False)
    op.create_index(
        "ix_bookings_expires_at_held",
        "bookings",
        ["expires_at"],
        unique=False,
        postgresql_where=sa.text("status = 'HELD'"),
    )

    op.create_table(
        "booking_seats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("show_id", sa.Integer(), nullable=False),
        sa.Column("seat_id", sa.Integer(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_booking_seats_booking_id_bookings",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["seat_id"],
            ["seats.id"],
            name="fk_booking_seats_seat_id_seats",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["show_id"],
            ["shows.id"],
            name="fk_booking_seats_show_id_shows",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_booking_seats"),
    )
    op.create_index(
        "uq_booking_seats_show_seat_active",
        "booking_seats",
        ["show_id", "seat_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("uq_booking_seats_show_seat_active", table_name="booking_seats")
    op.drop_table("booking_seats")

    op.drop_index("ix_bookings_expires_at_held", table_name="bookings")
    op.drop_index("ix_bookings_phone", table_name="bookings")
    op.drop_table("bookings")

    op.drop_table("shows")

    op.drop_index(
        "uq_seats_theatre_lower_row_label_number_live",
        table_name="seats",
    )
    op.drop_index("uq_seats_theatre_row_order_number_live", table_name="seats")
    op.drop_table("seats")

    op.drop_index("uq_theatres_lower_name_live", table_name="theatres")
    op.drop_table("theatres")
