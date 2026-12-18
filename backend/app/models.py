from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(150), nullable=False, default="Mike Reynolds")
    owner_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    owner_email: Mapped[str] = mapped_column(String(200), nullable=False)
    service_area: Mapped[str] = mapped_column(String(200), nullable=False, default="Austin & Dallas, TX")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="America/Chicago")
    business_hours_start: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    business_hours_end: Mapped[int] = mapped_column(Integer, nullable=False, default=19)
    followup_delay_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=48)
    auto_customer_followup_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    google_sheet_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    api_key: Mapped[str] = mapped_column(String(128), nullable=False, default="lonestar-demo-key")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    leads: Mapped[list["Lead"]] = relationship("Lead", back_populates="tenant")


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_type: Mapped[str] = mapped_column(String(100), nullable=False)
    zip_code: Mapped[str] = mapped_column(String(10), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Separate TCPA / A2P 10DLC consents
    sms_transactional_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sms_marketing_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Workflow tracking
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="standalone")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="New", index=True)
    sheets_sync_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    sheets_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    followup_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    followup_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="leads")
    notifications: Mapped[list["NotificationLog"]] = relationship("NotificationLog", back_populates="lead", cascade="all, delete-orphan")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    lead_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("leads.id"), index=True, nullable=True)
    tenant_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("tenants.id"), index=True, nullable=True)
    recipient_role: Mapped[str] = mapped_column(String(32), nullable=False)  # contractor | customer
    channel: Mapped[str] = mapped_column(String(16), nullable=False)  # sms | email
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)  # contractor_alert | customer_confirmation | contractor_followup | opt_out_reply
    destination: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="sandbox")  # twilio | resend | sandbox
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="sent")  # sent | failed | skipped_no_consent | skipped_opted_out
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead: Mapped["Lead | None"] = relationship("Lead", back_populates="notifications")


class OptOut(Base):
    __tablename__ = "opt_outs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    keyword: Mapped[str] = mapped_column(String(32), nullable=False, default="STOP")
    opted_out_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
