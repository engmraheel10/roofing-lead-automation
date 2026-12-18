from fastapi import APIRouter, Depends, Form
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import OptOut
from app.schemas import normalize_us_phone
from app.services.messaging import log_and_send_sms

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])

STOP_KEYWORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}
HELP_KEYWORDS = {"HELP", "INFO"}


@router.post("/twilio/inbound", response_class=PlainTextResponse)
def twilio_inbound_sms(
    From: str = Form(...),
    Body: str = Form(...),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    try:
        phone = normalize_us_phone(From)
    except ValueError:
        phone = From.strip()

    keyword = (Body or "").strip().upper().split()[0] if (Body or "").strip() else ""

    if keyword in STOP_KEYWORDS:
        existing = db.execute(select(OptOut).where(OptOut.phone == phone)).scalar_one_or_none()
        if not existing:
            db.add(OptOut(phone=phone, keyword=keyword))
            db.commit()
        reply = "You have been unsubscribed from SMS messages. No further texts will be sent. Reply START to resubscribe."
        log_and_send_sms(
            db,
            lead=None,
            tenant=None,
            recipient_role="customer",
            event_type="opt_out_reply",
            to_phone=phone,
            body=reply,
        )
        return PlainTextResponse(reply)

    if keyword in HELP_KEYWORDS:
        reply = "Lone Star Roofing Quote Alerts: Msg frequency varies. Msg & data rates may apply. Reply STOP to opt out or call (512) 555-0199."
        log_and_send_sms(
            db,
            lead=None,
            tenant=None,
            recipient_role="customer",
            event_type="help_reply",
            to_phone=phone,
            body=reply,
        )
        return PlainTextResponse(reply)

    return PlainTextResponse("Message received.")
