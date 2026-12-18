from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Roofing Lead Automation"
    database_url: str = "postgresql+psycopg://roofing:roofing_secret@postgres:5432/roofing_leads"
    secret_key: str = "change-me-in-production-lonestar-secret"
    public_api_base_url: str = "http://localhost:8200"
    allowed_origins: str = "http://localhost:3200,http://127.0.0.1:3200,http://localhost:8280,http://127.0.0.1:8280,http://localhost:8200"

    # Optional real Twilio credentials (falls back to local sandbox when empty)
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""

    # Optional real Resend API key (falls back to local sandbox when empty)
    resend_api_key: str = ""
    resend_from_email: str = "alerts@lonestarroofing-demo.example"

    # Optional real Google Sheets credentials (falls back to local CSV sandbox mirror when empty)
    google_service_account_json: str = ""
    google_sheet_id: str = ""

    # Local sandbox data dir
    data_dir: str = "/app/data"

    # Scheduler settings
    enable_scheduler: bool = True
    followup_poll_seconds: int = 60
    dedupe_window_minutes: int = 10

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def twilio_configured(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token and self.twilio_from_number)

    @property
    def resend_configured(self) -> bool:
        return bool(self.resend_api_key and self.resend_from_email)

    @property
    def sheets_configured(self) -> bool:
        return bool(self.google_service_account_json and self.google_sheet_id)

    @property
    def sandbox_sheet_path(self) -> Path:
        p = Path(self.data_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p / "sandbox_google_sheet.csv"


@lru_cache
def get_settings() -> Settings:
    return Settings()
