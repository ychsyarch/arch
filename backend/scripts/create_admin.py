import getpass
from app.database import SessionLocal
from app.models import User
from app.security import hash_password

username = input("Admin username: ").strip()
email = input("Admin email: ").strip()
password = getpass.getpass("Password (12+ chars): ")
if len(password) < 12:
    raise SystemExit("Password must have at least 12 characters")
db = SessionLocal()
try:
    if (
        db.query(User)
        .filter((User.username == username) | (User.email == email))
        .first()
    ):
        raise SystemExit("Username/email already exists")
    db.add(
        User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="admin",
        )
    )
    db.commit()
    print("Administrator created")
finally:
    db.close()
