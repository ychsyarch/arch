import base64
import hashlib
import hmac
import json
import secrets
import time

from argon2 import PasswordHasher, exceptions
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import User, RevokedToken

ph = PasswordHasher()
COOKIE = "ych_session"
SECRET = settings.jwt_secret


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return ph.verify(hashed, password)
    except (exceptions.VerifyMismatchError, exceptions.InvalidHashError):
        return False


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def issue_token(user_id: int, minutes: int = 30) -> str:
    if len(SECRET) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 characters")
    header = _b64(b'{"alg":"HS256","typ":"JWT"}')
    payload = _b64(
        json.dumps(
            {
                "sub": user_id,
                "exp": int(time.time()) + minutes * 60,
                "jti": secrets.token_hex(12),
            }
        ).encode()
    )
    body = f"{header}.{payload}"
    sig = _b64(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        head, payload, sig = token.split(".")
        body = f"{head}.{payload}"
        expected = _b64(
            hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig, expected):
            raise ValueError()
        data = json.loads(
            base64.urlsafe_b64decode(payload + "=" * ((4 - len(payload) % 4) % 4))
        )
        if int(data["exp"]) < int(time.time()):
            raise ValueError()
        if db.get(RevokedToken, str(data["jti"])):
            raise ValueError()
        user = db.get(User, int(data["sub"]))
    except Exception:
        raise HTTPException(401, "Invalid or expired session")
    if not user or not user.is_active:
        raise HTTPException(401, "Account is inactive")
    return user


def require_staff(user: User = Depends(current_user)) -> User:
    if user.role not in ("staff", "admin"):
        raise HTTPException(403, "Insufficient permissions")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admin role required")
    return user


def require_csrf(request: Request):
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    allowed = {origin.rstrip("/") for origin in settings.allowed_origins}
    if (request.headers.get("origin") or "").rstrip("/") not in allowed:
        raise HTTPException(403, "Invalid request origin")
    cookie = request.cookies.get("ych_csrf")
    header = request.headers.get("x-csrf-token")
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise HTTPException(403, "CSRF validation failed")
