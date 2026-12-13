from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import (
    COOKIE_SECURE,
    LOCKOUT_MINUTES,
    MAX_FAILED_LOGINS,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from app.db import get_db
from app.models import AuditEvent, User
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    rate_limiter,
    verify_password,
)

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])
bearer_scheme = HTTPBearer(auto_error=False)


class AuthCredentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    role: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RoleUpdateRequest(BaseModel):
    role: Literal["user", "admin"]


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    actor_user_id: str | None
    target_user_id: str | None
    email: str | None
    ip_address: str | None
    detail: str
    created_at: datetime


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _record_audit(
    db: Session,
    event_type: str,
    *,
    actor_user_id: str | None = None,
    target_user_id: str | None = None,
    email: str | None = None,
    ip_address: str | None = None,
    detail: str = "",
) -> None:
    db.add(
        AuditEvent(
            event_type=event_type,
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            email=email,
            ip_address=ip_address,
            detail=detail,
        )
    )


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth",
    )


def _enforce_rate_limit(scope: str, key: str) -> None:
    if not rate_limiter.allow(scope, key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please wait a minute and try again.",
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please log in to continue.",
        )
    payload = decode_token(credentials.credentials, expected_type="access")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please log in again.",
        )
    user = db.get(User, payload.get("sub"))
    if user is None or user.token_version != payload.get("ver"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is no longer valid. Please log in again.",
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access is required for this action.",
        )
    return user


@auth_router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(
    body: AuthCredentials,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = _client_ip(request)
    email = _normalize_email(str(body.email))
    _enforce_rate_limit("signup", ip)

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(email=email, password_hash=hash_password(body.password), role="user")
    db.add(user)
    db.flush()
    _record_audit(
        db,
        "signup",
        actor_user_id=user.id,
        target_user_id=user.id,
        email=user.email,
        ip_address=ip,
        detail="User registered",
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id, user.role, user.token_version)
    refresh_token = create_refresh_token(user.id, user.role, user.token_version)
    _set_refresh_cookie(response, refresh_token)
    return TokenResponse(access_token=access_token, user=UserOut.model_validate(user))


@auth_router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = _client_ip(request)
    email = _normalize_email(str(body.email))
    _enforce_rate_limit("login", f"{ip}:{email}")

    user = db.scalar(select(User).where(User.email == email))
    now = datetime.now(UTC)

    if user is None:
        _record_audit(
            db,
            "login_failed",
            email=email,
            ip_address=ip,
            detail="Unknown email",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.locked_until is not None and _as_utc(user.locked_until) > now:
        _record_audit(
            db,
            "login_failed",
            actor_user_id=user.id,
            target_user_id=user.id,
            email=user.email,
            ip_address=ip,
            detail="Account locked",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked after repeated failed logins. Try again later.",
        )

    if not verify_password(body.password, user.password_hash):
        user.failed_login_attempts += 1
        detail = f"Wrong password (attempt {user.failed_login_attempts})"
        if user.failed_login_attempts >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            _record_audit(
                db,
                "account_locked",
                actor_user_id=user.id,
                target_user_id=user.id,
                email=user.email,
                ip_address=ip,
                detail=f"Locked for {LOCKOUT_MINUTES} minutes after {MAX_FAILED_LOGINS} failures",
            )
        _record_audit(
            db,
            "login_failed",
            actor_user_id=user.id,
            target_user_id=user.id,
            email=user.email,
            ip_address=ip,
            detail=detail,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    _record_audit(
        db,
        "login_success",
        actor_user_id=user.id,
        target_user_id=user.id,
        email=user.email,
        ip_address=ip,
        detail="User logged in",
    )
    db.commit()

    access_token = create_access_token(user.id, user.role, user.token_version)
    refresh_token = create_refresh_token(user.id, user.role, user.token_version)
    _set_refresh_cookie(response, refresh_token)
    return TokenResponse(access_token=access_token, user=UserOut.model_validate(user))


@auth_router.post("/refresh", response_model=TokenResponse)
def refresh_session(
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not refresh_cookie:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active session found. Please log in.",
        )
    payload = decode_token(refresh_cookie, expected_type="refresh")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired. Please log in again.",
        )
    user = db.get(User, payload.get("sub"))
    if user is None or user.token_version != payload.get("ver"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revoked. Please log in again.",
        )
    access_token = create_access_token(user.id, user.role, user.token_version)
    new_refresh = create_refresh_token(user.id, user.role, user.token_version)
    _set_refresh_cookie(response, new_refresh)
    return TokenResponse(access_token=access_token, user=UserOut.model_validate(user))


@auth_router.post("/logout")
def logout(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user.token_version += 1
    _record_audit(
        db,
        "logout",
        actor_user_id=user.id,
        target_user_id=user.id,
        email=user.email,
        ip_address=_client_ip(request),
        detail="User logged out and tokens revoked",
    )
    db.commit()
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/auth")
    return {"message": "Logged out safely."}


@auth_router.get("/me", response_model=UserOut)
def read_me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@admin_router.get("/audit-events", response_model=list[AuditEventOut])
def list_audit_events(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AuditEventOut]:
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(100)).all()
    return [AuditEventOut.model_validate(r) for r in rows]


@admin_router.patch("/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    body: RoleUpdateRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    old_role = target.role
    target.role = body.role
    target.token_version += 1
    _record_audit(
        db,
        "role_change",
        actor_user_id=admin.id,
        target_user_id=target.id,
        email=target.email,
        ip_address=_client_ip(request),
        detail=f"Role changed from {old_role} to {body.role}",
    )
    db.commit()
    db.refresh(target)
    return UserOut.model_validate(target)
