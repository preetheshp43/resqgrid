"""
Authentication & RBAC User Endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.security import (
    Role,
    create_access_token,
    get_current_user,
    require_roles,
    verify_password,
)
from backend.database.session import get_db
from backend.models.domain import User
from backend.schemas.schemas import LoginRequest, TokenResponse, UserOut
from backend.services.audit import log_audit_event

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    token = create_access_token(user_id=user.id, username=user.username, role=user.role)
    log_audit_event(
        db,
        event_type="USER_LOGIN",
        entity_type="USER",
        entity_id=user.id,
        actor_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        summary=f"User {user.username} authenticated as {user.role}.",
    )
    db.commit()
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(Role.SYSTEM_ADMIN, Role.INCIDENT_COMMANDER)),
):
    return db.query(User).order_by(User.role, User.username).all()

