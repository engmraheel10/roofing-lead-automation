from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Lead, NotificationLog, OptOut, Tenant
from app.services.followup import send_contractor_followup_reminder
from app.services.messaging import build_quick_status_url
from app.services.sheets import read_sandbox_sheet_rows

router = APIRouter(tags=["demo"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.get("/demo", response_class=HTMLResponse)
def demo_inspector_page(request: Request) -> HTMLResponse:
    settings = get_settings()
    return templates.TemplateResponse(
        request=request,
        name="demo_inspector.html",
        context={
            "api_base": settings.public_api_base_url.rstrip("/"),
            "twilio_live": settings.twilio_configured,
            "resend_live": settings.resend_configured,
            "sheets_live": settings.sheets_configured,
        },
    )


@router.get("/api/v1/demo/state")
def get_demo_state(db: Session = Depends(get_db)) -> dict:
    leads = db.execute(select(Lead).order_by(Lead.created_at.desc()).limit(30)).scalars().all()
    logs = db.execute(select(NotificationLog).order_by(NotificationLog.created_at.desc()).limit(60)).scalars().all()
    opt_outs = db.execute(select(OptOut).order_by(OptOut.opted_out_at.desc()).limit(30)).scalars().all()

    return {
        "leads": [
            {
                "id": l.id,
                "full_name": l.full_name,
                "phone": l.phone,
                "email": l.email,
                "job_type": l.job_type,
                "zip_code": l.zip_code,
                "details": l.details,
                "source": l.source,
                "status": l.status,
                "sms_transactional_consent": l.sms_transactional_consent,
                "sms_marketing_consent": l.sms_marketing_consent,
                "sheets_sync_status": l.sheets_sync_status,
                "followup_sent_at": l.followup_sent_at.isoformat() if l.followup_sent_at else None,
                "created_at": l.created_at.isoformat(),
                "quick_quoted_url": build_quick_status_url(l.id, "Quoted"),
                "quick_won_url": build_quick_status_url(l.id, "Won"),
            }
            for l in leads
        ],
        "notifications": [
            {
                "id": n.id,
                "lead_id": n.lead_id,
                "recipient_role": n.recipient_role,
                "channel": n.channel,
                "event_type": n.event_type,
                "destination": n.destination,
                "subject": n.subject,
                "body": n.body,
                "provider": n.provider,
                "status": n.status,
                "created_at": n.created_at.isoformat(),
            }
            for n in logs
        ],
        "sheet_rows": read_sandbox_sheet_rows(),
        "opt_outs": [{"phone": o.phone, "keyword": o.keyword, "opted_out_at": o.opted_out_at.isoformat()} for o in opt_outs],
    }


@router.post("/api/v1/demo/trigger-followup/{lead_id}")
def demo_trigger_followup(lead_id: str, db: Session = Depends(get_db)) -> dict:
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if lead.status != "New":
        return {"triggered": False, "reason": f"Skipped because lead status is already '{lead.status}'."}

    tenant = db.get(Tenant, lead.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")

    send_contractor_followup_reminder(db, lead, tenant, datetime.now(timezone.utc))
    return {"triggered": True, "lead_id": lead.id, "message": "48-hour contractor reminder sent!"}
