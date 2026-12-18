from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.routers import demo, leads, webhooks
from app.services.followup import process_due_followups

settings = get_settings()
scheduler = BackgroundScheduler(timezone="UTC")


def _scheduled_followup_job() -> None:
    with SessionLocal() as db:
        process_due_followups(db)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if settings.enable_scheduler and not scheduler.running:
        scheduler.add_job(
            _scheduled_followup_job,
            trigger="interval",
            seconds=settings.followup_poll_seconds,
            id="contractor_followup_poll",
            replace_existing=True,
        )
        scheduler.start()
    try:
        yield
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(leads.router)
app.include_router(webhooks.router)
app.include_router(demo.router)


@app.get("/health")
def health_check() -> dict:
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": "connected",
        "mode": {
            "twilio": "live" if settings.twilio_configured else "sandbox",
            "resend": "live" if settings.resend_configured else "sandbox",
            "google_sheets": "live" if settings.sheets_configured else "sandbox",
        },
    }
