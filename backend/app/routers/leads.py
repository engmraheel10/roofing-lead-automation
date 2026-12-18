from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Lead, Tenant
from app.schemas import ALLOWED_STATUSES, LeadCreateRequest, LeadResponse
from app.security import verify_status_token
from app.services.messaging import dispatch_new_lead_workflow
from app.services.sheets import sync_lead_to_sheet

router = APIRouter(prefix="/api/v1/leads", tags=["leads"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.post("", response_model=LeadResponse)
def create_lead(payload: LeadCreateRequest, db: Session = Depends(get_db)) -> LeadResponse:
    settings = get_settings()
    tenant = db.execute(select(Tenant).where(Tenant.slug == payload.tenant_slug)).scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Unknown tenant '{payload.tenant_slug}'.")

    # Duplicate submission protection within dedupe window
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=settings.dedupe_window_minutes)
    existing = (
        db.execute(
            select(Lead)
            .where(
                Lead.tenant_id == tenant.id,
                Lead.phone == payload.phone,
                Lead.job_type == payload.job_type,
                Lead.created_at >= cutoff,
            )
            .order_by(Lead.created_at.desc())
        )
        .scalars()
        .first()
    )
    if existing:
        return LeadResponse(
            id=existing.id,
            tenant_slug=tenant.slug,
            full_name=existing.full_name,
            phone=existing.phone,
            email=existing.email,
            job_type=existing.job_type,
            zip_code=existing.zip_code,
            status=existing.status,
            duplicate=True,
            sms_transactional_consent=existing.sms_transactional_consent,
            sms_marketing_consent=existing.sms_marketing_consent,
            sheets_sync_status=existing.sheets_sync_status,
            confirmation_message=(
                f"We already received your {existing.job_type} request for {tenant.business_name}. "
                f"Our team will contact you shortly."
            ),
            demo_inspector_url=f"{settings.public_api_base_url.rstrip('/')}/demo",
            created_at=existing.created_at,
        )

    now_utc = datetime.now(timezone.utc)
    lead = Lead(
        tenant_id=tenant.id,
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        job_type=payload.job_type,
        zip_code=payload.zip_code,
        details=payload.details,
        photo_filename=payload.photo_filename,
        sms_transactional_consent=payload.sms_transactional_consent,
        sms_marketing_consent=payload.sms_marketing_consent,
        source=payload.source,
        status="New",
        followup_due_at=now_utc + timedelta(hours=tenant.followup_delay_hours),
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)

    # Execute automation workflow (Sheets + Contractor Alerts + Customer Confirmation)
    dispatch_new_lead_workflow(db, lead, tenant)
    db.refresh(lead)

    return LeadResponse(
        id=lead.id,
        tenant_slug=tenant.slug,
        full_name=lead.full_name,
        phone=lead.phone,
        email=lead.email,
        job_type=lead.job_type,
        zip_code=lead.zip_code,
        status=lead.status,
        duplicate=False,
        sms_transactional_consent=lead.sms_transactional_consent,
        sms_marketing_consent=lead.sms_marketing_consent,
        sheets_sync_status=lead.sheets_sync_status,
        confirmation_message=(
            f"Thanks {lead.full_name}! {tenant.business_name} received your {lead.job_type} "
            f"request and notified our estimator right away."
        ),
        demo_inspector_url=f"{settings.public_api_base_url.rstrip('/')}/demo",
        created_at=lead.created_at,
    )


@router.get("/{lead_id}/quick-status", response_class=HTMLResponse)
def quick_update_status(
    request: Request,
    lead_id: str,
    status: str = Query(...),
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if status not in ALLOWED_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status value.")
    if not verify_status_token(lead_id, status, token):
        raise HTTPException(status_code=403, detail="Invalid or expired action link.")

    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    tenant = db.get(Tenant, lead.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")

    lead.status = status
    lead.updated_at = datetime.now(timezone.utc)
    db.add(lead)
    db.commit()
    db.refresh(lead)

    # Sync updated status back to Google Sheets / sandbox mirror
    sync_lead_to_sheet(db, lead, tenant)

    return templates.TemplateResponse(
        request=request,
        name="quick_status_done.html",
        context={
            "lead": lead,
            "tenant": tenant,
            "demo_url": f"{get_settings().public_api_base_url.rstrip('/')}/demo",
        },
    )
