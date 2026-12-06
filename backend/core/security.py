"""
Authentication, password hashing (bcrypt), JWT verification, RBAC dependencies,
and cryptographic SHA-256 audit digest utilities.
"""

import datetime
import hashlib
import json
from typing import Any, Callable, Dict, Iterable, Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.database.session import get_db
from backend.models.domain import User


class Role:
    SYSTEM_ADMIN = "SYSTEM_ADMIN"
    INCIDENT_COMMANDER = "INCIDENT_COMMANDER"
    OPERATIONS_OFFICER = "OPERATIONS_OFFICER"
    FIELD_RESPONDER = "FIELD_RESPONDER"
    MEDICAL_OFFICER = "MEDICAL_OFFICER"
    OBSERVER = "OBSERVER"

    ALL = {
        SYSTEM_ADMIN,
        INCIDENT_COMMANDER,
        OPERATIONS_OFFICER,
        FIELD_RESPONDER,
        MEDICAL_OFFICER,
        OBSERVER,
    }


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt with a random salt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    expires_delta: Optional[datetime.timedelta] = None,
) -> str:
    """Sign a short-lived JWT access token."""
    now = datetime.datetime.now(datetime.timezone.utc)
    expire = now + (expires_delta or datetime.timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def compute_audit_sha256(payload: Dict[str, Any], previous_digest: str = "GENESIS") -> str:
    """
    Compute a deterministic cryptographic SHA-256 hex digest over a canonical JSON
    representation of the audit payload chained with the previous digest.
    """
    canonical = json.dumps(
        {"previous": previous_digest, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated active user from Bearer token."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token subject.",
        )
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated.",
        )
    return user


def get_optional_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Resolve user if Bearer token is present; otherwise None."""
    if not token:
        return None
    return get_current_user(token=token, db=db)


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """FastAPI dependency enforcing role-based access control."""
    allowed_set = set(allowed_roles)

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' lacks permission for this action. Required: {sorted(allowed_set)}",
            )
        return current_user

    return role_checker

