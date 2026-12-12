from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .models import User

LOCK_NAME = "ych_admin_account_guard"


def acquire_admin_account_guard(db: Session) -> None:
    """Serialize admin-account changes across MySQL workers and SQLite writers."""
    dialect = db.get_bind().dialect.name
    if dialect == "mysql":
        acquired = db.scalar(
            text("SELECT GET_LOCK(:lock_name, 15)"), {"lock_name": LOCK_NAME}
        )
        if acquired != 1:
            raise RuntimeError("Could not acquire administrator account lock")
    elif dialect == "sqlite":
        # A no-op UPDATE obtains SQLite's database write lock before counting admins.
        db.execute(
            text("UPDATE users SET is_active = is_active WHERE role = 'admin'")
        )
    else:
        # Lock matching admin rows on other databases that support FOR UPDATE.
        db.scalars(
            select(User).where(User.role == "admin", User.is_active.is_(True)).with_for_update()
        ).all()


def release_admin_account_guard(db: Session) -> None:
    if db.get_bind().dialect.name == "mysql":
        db.execute(text("SELECT RELEASE_LOCK(:lock_name)"), {"lock_name": LOCK_NAME})


def active_admin_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(User.id)).where(
                User.role == "admin", User.is_active.is_(True)
            )
        )
        or 0
    )
