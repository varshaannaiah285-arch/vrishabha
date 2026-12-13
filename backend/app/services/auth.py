from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserSession


VALID_ROLES = {
    "Administrator",
    "Municipal Authority",
    "Monitoring Operator",
    "Citizen",
}

PBKDF2_ITERATIONS = 120_000


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(plain_password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify password against stored PBKDF2-HMAC-SHA256 hash using constant-time comparison."""
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    dk = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return hmac.compare_digest(dk.hex(), expected_hex)


def hash_token(raw_token: str) -> str:
    """Hash bearer token before storing/querying in SQLite."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_user_session(db: Session, user: User, remember_me: bool = False) -> tuple[str, datetime]:
    """Generate a cryptographically random bearer token and persist its SHA-256 hash."""
    raw_token = f"vrs_{secrets.token_urlsafe(36)}"
    ttl = timedelta(days=7) if remember_me else timedelta(hours=12)
    expires_at = utcnow() + ttl
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        remember_me=remember_me,
        revoked=False,
        expires_at=expires_at,
        created_at=utcnow(),
    )
    db.add(session)
    db.commit()
    return raw_token, expires_at


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format.",
        )
    return parts[1].strip()


def get_current_session(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> UserSession:
    raw_token = _extract_bearer_token(authorization)
    token_digest = hash_token(raw_token)
    session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == token_digest)
        .first()
    )
    if not session or session.revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or has been signed out.",
        )
    exp = session.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired. Please sign in again.",
        )
    return session


def get_current_user(
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> User:
    user = db.query(User).filter(User.id == session.user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user account is inactive or missing.",
        )
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Enforce strict Administrator-only RBAC at the backend API layer."""
    if current_user.role != "Administrator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges are required for this action.",
        )
    return current_user


def get_optional_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve authenticated user if Bearer token is sent; return None for anonymous requests."""
    if not authorization:
        return None
    session = get_current_session(authorization=authorization, db=db)
    return db.query(User).filter(User.id == session.user_id, User.is_active.is_(True)).first()
