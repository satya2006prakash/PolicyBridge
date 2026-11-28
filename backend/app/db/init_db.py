"""
PolicyBridge AI — Database initialisation and seeding
"""
import logging
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models.models import User
from app.db.session import SessionLocal, create_tables

logger = logging.getLogger(__name__)


def seed_admin_user(db: Session) -> None:
    """Create the default admin user if missing, and ensure it remains active."""
    existing = db.query(User).filter(User.email == settings.seed_admin_email).first()
    if existing:
        if not existing.is_active:
            existing.is_active = True
            db.commit()
            logger.info(f"Re-activated seed admin user: {settings.seed_admin_email}")
        else:
            logger.info("Admin user already exists, skipping seed.")
        return

    admin = User(
        name=settings.seed_admin_name,
        email=settings.seed_admin_email,
        password_hash=hash_password(settings.seed_admin_password),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    logger.info(f"Seeded admin user: {settings.seed_admin_email}")


def init_db() -> None:
    """Create tables and seed initial data."""
    logger.info("Creating database tables...")
    create_tables()
    db = SessionLocal()
    try:
        seed_admin_user(db)
    finally:
        db.close()
    logger.info("Database initialisation complete.")
