import getpass
from app.database import SessionLocal
from app.models import User
from app.security import hash_password
from app.admin_guard import (
    acquire_admin_account_guard,
    active_admin_count,
    release_admin_account_guard,
)


def create_first_admin(db, username: str, email: str, password: str) -> None:
    if len(username) < 2 or len(username) > 80 or "@" not in email:
        raise ValueError("Invalid administrator username or email")
    if len(password) < 12 or len(password) > 128:
        raise ValueError("Password must be 12 to 128 characters")
    password_hash = hash_password(password)
    acquire_admin_account_guard(db)
    try:
        if active_admin_count(db):
            raise ValueError("An active administrator already exists")
        if db.query(User).filter((User.username == username) | (User.email == email)).first():
            raise ValueError("Username/email already exists")
        db.add(User(username=username, email=email, password_hash=password_hash, role="admin"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        release_admin_account_guard(db)


def main() -> None:
    username = input("Admin username: ").strip()
    email = input("Admin email: ").strip()
    password = getpass.getpass("Password (12+ chars): ")
    db = SessionLocal()
    try:
        create_first_admin(db, username, email, password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        db.close()
    print("Administrator created")


if __name__ == "__main__":
    main()
