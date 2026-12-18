from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Lead, NotificationLog, OptOut
from app.security import create_status_token
from app.services import sheets as sheets_service
from app.services.followup import process_due_followups


def test_stop_webhook_opts_out_and_blocks_future_sms(client, db_session):
    resp = client.post("/api/v1/webhooks/twilio/inbound", data={"From": "(512) 555-0191", "Body": "stop"})
    assert resp.status_code == 200
    assert "unsubscribed" in resp.text.lower()

    opt_out = db_session.execute(select(OptOut).where(OptOut.phone == "+15125550191")).scalar_one_or_none()
    assert opt_out is not None

    lead_resp = client.post(
        "/api/v1/leads",
        json={
            "full_name": "Opted Out User",
            "phone": "5125550191",
            "job_type": "Roof Replacement",
            "zip_code": "78704",
            "sms_transactional_consent": True,
        },
    )
    assert lead_resp.status_code == 200
    lead_id = lead_resp.json()["id"]

    logs = db_session.execute(select(NotificationLog).where(NotificationLog.lead_id == lead_id)).scalars().all()
    cust_sms = [l for l in logs if l.recipient_role == "customer" and l.channel == "sms"][0]
    assert cust_sms.status == "skipped_opted_out"


def test_quick_status_link_stops_48h_reminder(client, db_session):
    lead_resp = client.post(
        "/api/v1/leads",
        json={
            "full_name": "Carlos Rivera",
            "phone": "5125550166",
            "job_type": "Storm / Hail Damage Repair",
            "zip_code": "75201",
            "sms_transactional_consent": True,
        },
    )
    lead_id = lead_resp.json()["id"]

    token = create_status_token(lead_id, "Quoted")
    quick_resp = client.get(f"/api/v1/leads/{lead_id}/quick-status?status=Quoted&token={token}")
    assert quick_resp.status_code == 200
    assert "Quoted" in quick_resp.text

    # Fast-forward 72 hours during daytime America/Chicago
    future = datetime.now(timezone.utc) + timedelta(hours=72)
    sent = process_due_followups(db_session, now_utc=future, ignore_business_hours=True)
    assert sent == 0


def test_48h_followup_fires_contractor_reminder_when_still_new(client, db_session):
    lead_resp = client.post(
        "/api/v1/leads",
        json={
            "full_name": "Sarah Connor",
            "phone": "5125550155",
            "job_type": "Roof Replacement",
            "zip_code": "78702",
            "sms_transactional_consent": True,
        },
    )
    lead_id = lead_resp.json()["id"]

    future = datetime.now(timezone.utc) + timedelta(hours=49)
    sent = process_due_followups(db_session, now_utc=future, ignore_business_hours=True)
    assert sent == 1

    # Running a second time must not duplicate the reminder
    sent_again = process_due_followups(db_session, now_utc=future + timedelta(hours=1), ignore_business_hours=True)
    assert sent_again == 0

    logs = db_session.execute(
        select(NotificationLog).where(
            NotificationLog.lead_id == lead_id,
            NotificationLog.event_type == "contractor_followup",
        )
    ).scalars().all()
    assert len(logs) == 2  # SMS + email to contractor


def test_google_sheets_outage_does_not_fail_lead_intake(client, db_session, monkeypatch):
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", '{"type":"service_account"}')
    monkeypatch.setenv("GOOGLE_SHEET_ID", "fake-sheet-id")
    from app.config import get_settings

    get_settings.cache_clear()

    def boom(_sheet_id, _row):
        raise RuntimeError("Simulated Google Sheets API 503 outage")

    monkeypatch.setattr(sheets_service, "_sync_google_sheets_live", boom)

    resp = client.post(
        "/api/v1/leads",
        json={
            "full_name": "Resilient Lead",
            "phone": "5125550133",
            "job_type": "Leak Repair",
            "zip_code": "78703",
            "sms_transactional_consent": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["sheets_sync_status"] == "failed"

    saved = db_session.get(Lead, data["id"])
    assert saved is not None
    assert "Simulated Google Sheets API 503 outage" in (saved.sheets_sync_error or "")
