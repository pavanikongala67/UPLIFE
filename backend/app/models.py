
from datetime import date, datetime, timezone

from sqlalchemy import String, ForeignKey, Date, DateTime, Boolean, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    username: Mapped[str] = mapped_column(String(30), unique=True)
    alt_phone: Mapped[str] = mapped_column(String(10))
    dob: Mapped[date]
    password_hash: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(default=True)

    role: Mapped[str] = mapped_column(
        String(20), default="customer", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(32), primary_key=True)
    expires_at: Mapped[int]


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    medicine_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    dosage: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    frequency: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    start_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    end_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    reminder_times: Mapped[list] = mapped_column(
        JSON, default=list
    )

    notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    message: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    notification_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    related_type: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    related_id: Mapped[int | None] = mapped_column(
        nullable=True
    )

    scheduled_for: Mapped[datetime | None] = mapped_column(
        nullable=True
    )

    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    is_sent: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    document_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    stored_filename: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True
    )

    file_path: Mapped[str] = mapped_column(
        String(500), nullable=False
    )

    mime_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    file_size: Mapped[int] = mapped_column(nullable=False)

    extracted_text: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    summary: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
