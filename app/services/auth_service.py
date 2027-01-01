from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    verify_password,
    hash_password,
    generate_token,
    hash_token
)
from app.models.user import User
from app.models.auth_session import AuthSession
from app.schemas.auth import LoginRequest, TokenResponse


ACCESS_TOKEN_MINUTES = 15
REFRESH_TOKEN_DAYS = 7

DUMMY_PASSWORD_HASH = hash_password(generate_token())


def login_user(
    db: Session,
    request: LoginRequest
) -> TokenResponse:

    email = request.email.lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    password = request.password.get_secret_value()

    password_valid = verify_password(
        password,
        user.password_hash if user else DUMMY_PASSWORD_HASH
    )

    if not user or not password_valid or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    access_token = generate_token()
    refresh_token = generate_token()

    now = datetime.now(timezone.utc)

    session = AuthSession(
        user_id=user.id,
        access_token_hash=hash_token(access_token),
        refresh_token_hash=hash_token(refresh_token),
        access_expires_at=now + timedelta(
            minutes=ACCESS_TOKEN_MINUTES
        ),
        refresh_expires_at=now + timedelta(
            days=REFRESH_TOKEN_DAYS
        )
    )

    db.add(session)
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=ACCESS_TOKEN_MINUTES * 60
    )


from app.schemas.auth import RefreshRequest


def refresh_session(
    db: Session,
    request: RefreshRequest
) -> TokenResponse:

    now = datetime.now(timezone.utc)

    session = db.scalar(
        select(AuthSession)
        .join(User, User.id == AuthSession.user_id)
        .where(
            AuthSession.refresh_token_hash == hash_token(
                request.refresh_token.get_secret_value()
            ),
            AuthSession.revoked_at.is_(None),
            AuthSession.refresh_expires_at > now,
            User.is_active.is_(True)
        )
        .with_for_update(of=AuthSession)
    )

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token"
        )

    access_token = generate_token()
    refresh_token = generate_token()

    session.access_token_hash = hash_token(access_token)
    session.refresh_token_hash = hash_token(refresh_token)

    session.access_expires_at = min(
        now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
        session.refresh_expires_at
    )

    expires_in = int(
        (session.access_expires_at - now).total_seconds()
    )

    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in
    )
