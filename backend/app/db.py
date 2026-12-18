from collections.abc import Generator
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.models import Base, Tenant

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, future=True, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_default_tenant(db: Session) -> Tenant:
    existing = db.execute(select(Tenant).where(Tenant.slug == "lone-star-roofing")).scalar_one_or_none()
    if existing:
        return existing

    tenant = Tenant(
        slug="lone-star-roofing",
        business_name="Lone Star Roofing",
        owner_name="Mike Reynolds",
        owner_phone="+15125550199",
        owner_email="owner@lonestarroofing-demo.example",
        service_area="Austin & Dallas, TX",
        timezone="America/Chicago",
        business_hours_start=8,
        business_hours_end=19,
        followup_delay_hours=48,
        auto_customer_followup_enabled=False,
        google_sheet_id=settings.google_sheet_id or None,
        api_key="lonestar-demo-key",
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_default_tenant(db)
