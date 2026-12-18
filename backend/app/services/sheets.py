import csv
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Lead, Tenant

SHEET_HEADERS = [
    "Lead ID",
    "Created At (Local)",
    "Name",
    "Phone",
    "Email",
    "Job Type",
    "ZIP",
    "Details",
    "Source",
    "Status",
    "SMS Transactional Consent",
    "SMS Marketing Consent",
]


def _format_row(lead: Lead, tenant: Tenant) -> list[str]:
    tz = ZoneInfo(tenant.timezone or "America/Chicago")
    created_local = lead.created_at.astimezone(tz).strftime("%Y-%m-%d %I:%M %p %Z")
    return [
        lead.id,
        created_local,
        lead.full_name,
        lead.phone,
        lead.email or "",
        lead.job_type,
        lead.zip_code,
        (lead.details or "").replace("\n", " ").strip(),
        lead.source,
        lead.status,
        "Yes" if lead.sms_transactional_consent else "No",
        "Yes" if lead.sms_marketing_consent else "No",
    ]


def _upsert_local_csv(csv_path: Path, row: list[str]) -> None:
    rows: list[list[str]] = []
    if csv_path.exists():
        with csv_path.open("r", newline="", encoding="utf-8") as f:
            reader = list(csv.reader(f))
            if reader:
                rows = reader[1:]

    updated = False
    for idx, existing in enumerate(rows):
        if existing and existing[0] == row[0]:
            rows[idx] = row
            updated = True
            break
    if not updated:
        rows.append(row)

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(SHEET_HEADERS)
        writer.writerows(rows)


def read_sandbox_sheet_rows() -> list[dict[str, str]]:
    csv_path = get_settings().sandbox_sheet_path
    if not csv_path.exists():
        return []
    with csv_path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _sync_google_sheets_live(sheet_id: str, row: list[str]) -> None:
    import gspread
    from google.oauth2.service_account import Credentials

    settings = get_settings()
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    raw_creds = settings.google_service_account_json.strip()
    if raw_creds.startswith("{"):
        creds = Credentials.from_service_account_info(json.loads(raw_creds), scopes=scopes)
    else:
        creds = Credentials.from_service_account_file(raw_creds, scopes=scopes)

    client = gspread.authorize(creds)
    worksheet = client.open_by_key(sheet_id).sheet1

    existing_header = worksheet.row_values(1)
    if existing_header != SHEET_HEADERS:
        worksheet.update("A1:L1", [SHEET_HEADERS])

    cell = worksheet.find(row[0], in_column=1)
    if cell:
        worksheet.update(f"A{cell.row}:L{cell.row}", [row])
    else:
        worksheet.append_row(row, value_input_option="USER_ENTERED")


def sync_lead_to_sheet(db: Session, lead: Lead, tenant: Tenant) -> str:
    settings = get_settings()
    row = _format_row(lead, tenant)

    # Always keep the local sandbox mirror up to date for instant demo inspection
    _upsert_local_csv(settings.sandbox_sheet_path, row)

    sheet_id = tenant.google_sheet_id or settings.google_sheet_id
    if settings.sheets_configured and sheet_id:
        try:
            _sync_google_sheets_live(sheet_id, row)
            lead.sheets_sync_status = "synced_google"
            lead.sheets_sync_error = None
        except Exception as exc:  # noqa: BLE001 - never fail lead capture on external sheet outage
            lead.sheets_sync_status = "failed"
            lead.sheets_sync_error = str(exc)[:500]
    else:
        lead.sheets_sync_status = "synced_sandbox"
        lead.sheets_sync_error = None

    db.add(lead)
    db.commit()
    return lead.sheets_sync_status
