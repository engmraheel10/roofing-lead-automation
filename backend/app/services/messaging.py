import time

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Lead, NotificationLog, OptOut, Tenant
from app.security import create_status_token
from app.services.sheets import sync_lead_to_sheet


def is_opted_out(db: Session, phone: str) -> bool:
    existing = db.execute(select(OptOut).where(OptOut.phone == phone)).scalar_one_or_none()
    return existing is not None


def build_quick_status_url(lead_id: str, status: str) -> str:
    base = get_settings().public_api_base_url.rstrip("/")
    token = create_status_token(lead_id, status)
    return f"{base}/api/v1/leads/{lead_id}/quick-status?status={status}&token={token}"


def _send_twilio_sms(to_phone: str, body: str) -> tuple[bool, int, str | None]:
    settings = get_settings()
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
    last_error: str | None = None
    for attempt in range(1, 4):
        try:
            resp = httpx.post(
                url,
                data={"From": settings.twilio_from_number, "To": to_phone, "Body": body},
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                timeout=10.0,
            )
            if 200 <= resp.status_code < 300:
                return True, attempt, None
            last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)[:200]
        if attempt < 3:
            time.sleep(0.2 * attempt)
    return False, 3, last_error


def _send_resend_email(to_email: str, subject: str, body: str) -> tuple[bool, int, str | None]:
    settings = get_settings()
    last_error: str | None = None
    for attempt in range(1, 4):
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={
                    "from": settings.resend_from_email,
                    "to": [to_email],
                    "subject": subject,
                    "text": body,
                },
                timeout=10.0,
            )
            if 200 <= resp.status_code < 300:
                return True, attempt, None
            last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)[:200]
        if attempt < 3:
            time.sleep(0.2 * attempt)
    return False, 3, last_error


def log_and_send_sms(
    db: Session,
    *,
    lead: Lead | None,
    tenant: Tenant | None,
    recipient_role: str,
    event_type: str,
    to_phone: str,
    body: str,
    override_status: str | None = None,
) -> NotificationLog:
    settings = get_settings()

    if override_status:
        log = NotificationLog(
            lead_id=lead.id if lead else None,
            tenant_id=tenant.id if tenant else None,
            recipient_role=recipient_role,
            channel="sms",
            event_type=event_type,
            destination=to_phone,
            body=body,
            provider="sandbox",
            status=override_status,
            attempts=0,
        )
        db.add(log)
        db.commit()
        return log

    if settings.twilio_configured:
        ok, attempts, err = _send_twilio_sms(to_phone, body)
        provider = "twilio"
        status = "sent" if ok else "failed"
    else:
        provider, status, attempts, err = "sandbox", "sent", 1, None

    log = NotificationLog(
        lead_id=lead.id if lead else None,
        tenant_id=tenant.id if tenant else None,
        recipient_role=recipient_role,
        channel="sms",
        event_type=event_type,
        destination=to_phone,
        body=body,
        provider=provider,
        status=status,
        attempts=attempts,
        error_message=err,
    )
    db.add(log)
    db.commit()
    return log


def log_and_send_email(
    db: Session,
    *,
    lead: Lead | None,
    tenant: Tenant | None,
    recipient_role: str,
    event_type: str,
    to_email: str,
    subject: str,
    body: str,
) -> NotificationLog:
    settings = get_settings()
    if settings.resend_configured:
        ok, attempts, err = _send_resend_email(to_email, subject, body)
        provider = "resend"
        status = "sent" if ok else "failed"
    else:
        provider, status, attempts, err = "sandbox", "sent", 1, None

    log = NotificationLog(
        lead_id=lead.id if lead else None,
        tenant_id=tenant.id if tenant else None,
        recipient_role=recipient_role,
        channel="email",
        event_type=event_type,
        destination=to_email,
        subject=subject,
        body=body,
        provider=provider,
        status=status,
        attempts=attempts,
        error_message=err,
    )
    db.add(log)
    db.commit()
    return log


def dispatch_new_lead_workflow(db: Session, lead: Lead, tenant: Tenant) -> None:
    # 1. Sync to Google Sheets (and local sandbox mirror)
    sync_lead_to_sheet(db, lead, tenant)

    # 2. Contractor instant alerts (SMS + Email) with 1-click signed status links
    quoted_url = build_quick_status_url(lead.id, "Quoted")
    won_url = build_quick_status_url(lead.id, "Won")

    contractor_sms = (
        f"New roofing lead! {lead.full_name} (ZIP {lead.zip_code}) - {lead.job_type}. "
        f"Phone: {lead.phone}. "
        f"Tap once quoted to stop 48h reminder: {quoted_url}"
    )
    log_and_send_sms(
        db,
        lead=lead,
        tenant=tenant,
        recipient_role="contractor",
        event_type="contractor_alert",
        to_phone=tenant.owner_phone,
        body=contractor_sms,
    )

    contractor_email_subject = f"New Roofing Lead: {lead.full_name} ({lead.job_type} - {lead.zip_code})"
    contractor_email_body = (
        f"Hi {tenant.owner_name},\n\n"
        f"You have a new quote request from your {lead.source} site:\n"
        f"- Name: {lead.full_name}\n"
        f"- Phone: {lead.phone}\n"
        f"- Email: {lead.email or 'Not provided'}\n"
        f"- Job Type: {lead.job_type}\n"
        f"- ZIP Code: {lead.zip_code}\n"
        f"- Details: {lead.details or 'None provided'}\n"
        f"- Transactional SMS Consent: {'Yes' if lead.sms_transactional_consent else 'No'}\n\n"
        f"1-Click Actions (no login needed):\n"
        f"Mark Quoted (Stop 48h Reminder): {quoted_url}\n"
        f"Mark Won: {won_url}\n"
    )
    log_and_send_email(
        db,
        lead=lead,
        tenant=tenant,
        recipient_role="contractor",
        event_type="contractor_alert",
        to_email=tenant.owner_email,
        subject=contractor_email_subject,
        body=contractor_email_body,
    )

    # 3. Customer confirmation (SMS only if explicit transactional consent & not opted out)
    customer_sms_body = (
        f"Thanks for contacting {tenant.business_name}. We received your {lead.job_type} "
        f"request (ZIP {lead.zip_code}) and our team will reach out shortly. "
        f"Reply STOP to opt out, HELP for help."
    )
    if not lead.sms_transactional_consent:
        log_and_send_sms(
            db,
            lead=lead,
            tenant=tenant,
            recipient_role="customer",
            event_type="customer_confirmation",
            to_phone=lead.phone,
            body=customer_sms_body,
            override_status="skipped_no_consent",
        )
    elif is_opted_out(db, lead.phone):
        log_and_send_sms(
            db,
            lead=lead,
            tenant=tenant,
            recipient_role="customer",
            event_type="customer_confirmation",
            to_phone=lead.phone,
            body=customer_sms_body,
            override_status="skipped_opted_out",
        )
    else:
        log_and_send_sms(
            db,
            lead=lead,
            tenant=tenant,
            recipient_role="customer",
            event_type="customer_confirmation",
            to_phone=lead.phone,
            body=customer_sms_body,
        )

    if lead.email:
        log_and_send_email(
            db,
            lead=lead,
            tenant=tenant,
            recipient_role="customer",
            event_type="customer_confirmation",
            to_email=lead.email,
            subject=f"We received your {lead.job_type} request - {tenant.business_name}",
            body=(
                f"Hi {lead.full_name},\n\n"
                f"Thanks for contacting {tenant.business_name}. We have received your request for "
                f"{lead.job_type} in ZIP {lead.zip_code}.\n"
                f"A team member will reach out shortly. Need immediate help? Call us at {tenant.owner_phone}.\n\n"
                f"— {tenant.business_name}\n"
            ),
        )
