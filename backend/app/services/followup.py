from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Lead, Tenant
from app.services.messaging import build_quick_status_url, log_and_send_email, log_and_send_sms


def is_within_business_hours(now_utc: datetime, tenant: Tenant) -> bool:
    tz = ZoneInfo(tenant.timezone or "America/Chicago")
    local_hour = now_utc.astimezone(tz).hour
    return tenant.business_hours_start <= local_hour < tenant.business_hours_end


def send_contractor_followup_reminder(db: Session, lead: Lead, tenant: Tenant, now_utc: datetime) -> None:
    quoted_url = build_quick_status_url(lead.id, "Quoted")
    won_url = build_quick_status_url(lead.id, "Won")

    sms_body = (
        f"48h Reminder: {lead.full_name}'s {lead.job_type} inquiry (ZIP {lead.zip_code}) "
        f"is still marked New. Have you contacted them? Call: {lead.phone} | "
        f"Mark Quoted: {quoted_url}"
    )
    log_and_send_sms(
        db,
        lead=lead,
        tenant=tenant,
        recipient_role="contractor",
        event_type="contractor_followup",
        to_phone=tenant.owner_phone,
        body=sms_body,
    )

    log_and_send_email(
        db,
        lead=lead,
        tenant=tenant,
        recipient_role="contractor",
        event_type="contractor_followup",
        to_email=tenant.owner_email,
        subject=f"Follow-Up Reminder: {lead.full_name} ({lead.job_type}) is still marked New",
        body=(
            f"Hi {tenant.owner_name},\n\n"
            f"{lead.full_name}'s {lead.job_type} inquiry (ZIP {lead.zip_code}, Phone: {lead.phone}) "
            f"is still marked New after {tenant.followup_delay_hours} hours.\n\n"
            f"Have you contacted them?\n"
            f"- Mark Quoted (Stop Reminders): {quoted_url}\n"
            f"- Mark Won: {won_url}\n"
        ),
    )

    lead.followup_sent_at = now_utc
    db.add(lead)
    db.commit()


def process_due_followups(
    db: Session,
    *,
    now_utc: datetime | None = None,
    ignore_business_hours: bool = False,
) -> int:
    now = now_utc or datetime.now(timezone.utc)
    due_leads = (
        db.execute(
            select(Lead)
            .where(
                Lead.status == "New",
                Lead.followup_sent_at.is_(None),
                Lead.followup_due_at <= now,
            )
            .order_by(Lead.created_at.asc())
        )
        .scalars()
        .all()
    )

    sent_count = 0
    for lead in due_leads:
        tenant = db.get(Tenant, lead.tenant_id)
        if not tenant:
            continue
        if not ignore_business_hours and not is_within_business_hours(now, tenant):
            continue
        send_contractor_followup_reminder(db, lead, tenant, now)
        sent_count += 1
    return sent_count
