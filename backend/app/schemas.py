import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_JOB_TYPES = (
    "Roof Replacement",
    "Storm / Hail Damage Repair",
    "Leak Repair",
    "Free Roof Inspection",
    "Commercial Roofing",
)

ALLOWED_STATUSES = ("New", "Contacted", "Quoted", "Won", "Lost")


def normalize_us_phone(raw: str) -> str:
    digits = re.sub(r"\D+", "", raw or "")
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        raise ValueError("Enter a valid 10-digit US phone number (e.g. (512) 555-0142).")
    return f"+1{digits}"


class LeadCreateRequest(BaseModel):
    tenant_slug: str = Field(default="lone-star-roofing", min_length=2, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(..., min_length=10, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    job_type: str = Field(..., min_length=2, max_length=100)
    zip_code: str = Field(..., min_length=5, max_length=10)
    details: str | None = Field(default=None, max_length=2000)
    photo_filename: str | None = Field(default=None, max_length=255)
    sms_transactional_consent: bool = False
    sms_marketing_consent: bool = False
    source: Literal["standalone", "wordpress", "api"] = "standalone"

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Please enter your full name.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_us_phone(v)

    @field_validator("zip_code")
    @classmethod
    def validate_zip(cls, v: str) -> str:
        cleaned = v.strip()
        if not re.fullmatch(r"\d{5}(-\d{4})?", cleaned):
            raise ValueError("Enter a valid 5-digit US ZIP code (e.g. 75201).")
        return cleaned[:5]

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Enter a valid email address or leave it blank.")
        return cleaned.lower()


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_slug: str
    full_name: str
    phone: str
    email: str | None
    job_type: str
    zip_code: str
    status: str
    duplicate: bool = False
    sms_transactional_consent: bool
    sms_marketing_consent: bool
    sheets_sync_status: str
    confirmation_message: str
    demo_inspector_url: str
    created_at: datetime
