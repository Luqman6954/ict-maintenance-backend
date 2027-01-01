from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.db.session import get_db
from app.models.auth_session import AuthSession
from app.models.user import User


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    session: AuthSession


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> AuthContext:

    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    if not credentials:
        raise unauthorized

    result = db.execute(
        select(AuthSession, User)
        .join(User, User.id == AuthSession.user_id)
        .where(
            AuthSession.access_token_hash ==
            hash_token(credentials.credentials),
            AuthSession.revoked_at.is_(None),
            AuthSession.access_expires_at >
            datetime.now(timezone.utc),
            User.is_active.is_(True)
        )
    ).one_or_none()

    if result is None:
        raise unauthorized

    session, user = result

    return AuthContext(user=user, session=session)


def get_current_user(
    auth: AuthContext = Depends(get_current_auth)
) -> User:

    return auth.user


def require_admin(
    user: User = Depends(get_current_user)
) -> User:

    if user.role != "ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required"
        )

    return user
