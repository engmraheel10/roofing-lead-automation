from sqlalchemy import select

from app.models import Lead, NotificationLog


def test_create_lead_persists_syncs_and_notifies(client, db_session):
    payload = {
        "tenant_slug": "lone-star-roofing",
        "full_name": "John Smith",
        "phone": "(512) 555-0142",
        "email": "john@example.com",
        "job_type": "Roof Replacement",
        "zip_code": "75201",
        "details": "20-year-old shingle roof, hail damage on west side.",
        "sms_transactional_consent": True,
        "sms_marketing_consent": False,
        "source": "standalone",
    }

    resp = client.post("/api/v1/leads", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["duplicate"] is False
    assert data["phone"] == "+15125550142"
    assert data["status"] == "New"
    assert data["sheets_sync_status"] == "synced_sandbox"
    assert data["sms_transactional_consent"] is True
    assert data["sms_marketing_consent"] is False

    logs = db_session.execute(select(NotificationLog).where(NotificationLog.lead_id == data["id"])).scalars().all()
    events = {(l.recipient_role, l.channel, l.status) for l in logs}
    assert ("contractor", "sms", "sent") in events
    assert ("contractor", "email", "sent") in events
    assert ("customer", "sms", "sent") in events
    assert ("customer", "email", "sent") in events


def test_duplicate_submission_within_window_does_not_spam(client, db_session):
    payload = {
        "full_name": "Jane Doe",
        "phone": "512-555-0188",
        "job_type": "Leak Repair",
        "zip_code": "78701",
        "sms_transactional_consent": True,
    }
    first = client.post("/api/v1/leads", json=payload)
    assert first.status_code == 200
    assert first.json()["duplicate"] is False

    second = client.post("/api/v1/leads", json=payload)
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["id"] == first.json()["id"]

    leads = db_session.execute(select(Lead)).scalars().all()
    assert len(leads) == 1


def test_unchecked_sms_consent_blocks_customer_sms(client, db_session):
    payload = {
        "full_name": "Mark Taylor",
        "phone": "2145550177",
        "email": "mark@example.com",
        "job_type": "Free Roof Inspection",
        "zip_code": "75204",
        "sms_transactional_consent": False,
        "sms_marketing_consent": False,
    }
    resp = client.post("/api/v1/leads", json=payload)
    assert resp.status_code == 200
    lead_id = resp.json()["id"]

    logs = db_session.execute(select(NotificationLog).where(NotificationLog.lead_id == lead_id)).scalars().all()
    customer_sms = [l for l in logs if l.recipient_role == "customer" and l.channel == "sms"]
    customer_email = [l for l in logs if l.recipient_role == "customer" and l.channel == "email"]
    assert len(customer_sms) == 1
    assert customer_sms[0].status == "skipped_no_consent"
    assert len(customer_email) == 1
    assert customer_email[0].status == "sent"


def test_invalid_phone_and_zip_rejected(client):
    resp = client.post(
        "/api/v1/leads",
        json={
            "full_name": "Bad Input",
            "phone": "12345",
            "job_type": "Leak Repair",
            "zip_code": "ABCDE",
        },
    )
    assert resp.status_code == 422
