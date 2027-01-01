from fastapi import APIRouter, Depends, Response, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.rate_limit import (
    LoginRateLimiter,
    get_login_rate_limiter
)
from app.schemas.auth import LoginRequest, TokenResponse
from app.services.auth_service import login_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/login",
    response_model=TokenResponse
)
def login(
    request: LoginRequest,
    response: Response,
    http_request: Request,
    db: Session = Depends(get_db),
    limiter: LoginRateLimiter = Depends(get_login_rate_limiter)
):

    response.headers["Cache-Control"] = "no-store"

    ip_address = (
        http_request.client.host
        if http_request.client else "unknown"
    )

    limiter.check(
        email=request.email,
        ip_address=ip_address
    )

    return login_user(db, request)


from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse


@router.get("/me", response_model=UserResponse)
def me(
    user: User = Depends(get_current_user)
):

    return user


from datetime import datetime, timezone

from app.api.dependencies import AuthContext, get_current_auth
from app.schemas.auth import RefreshRequest
from app.services.auth_service import refresh_session


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: RefreshRequest,
    response: Response,
    db: Session = Depends(get_db)
):

    response.headers["Cache-Control"] = "no-store"

    return refresh_session(db, request)


@router.post(
    "/logout",
    status_code=204,
    response_class=Response
)
def logout(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db)
):

    auth.session.revoked_at = datetime.now(timezone.utc)

    db.commit()

    return Response(status_code=204)
