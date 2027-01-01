from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    Response
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.core.rate_limit import LoginRateLimiter
from app.core.security import hash_token
from app.db.session import get_db
from app.models.user import User

from app.schemas.registration_request import (
    RegistrationStatus,
    RegistrationRequestCreate,
    RegistrationStatusResponse,
    RegistrationDecision,
    RegistrationRequestResponse,
    RegistrationRequestPage
)

from app.services.registration_service import (
    validate_registration_token,
    submit_registration,
    get_registration_status,
    list_registration_requests,
    decide_registration
)


router = APIRouter(
    tags=["Automatic Device Registration"]
)


class RegistrationRateLimiter(LoginRateLimiter):

    ACCOUNT_LIMIT = 8
    IP_LIMIT = 60

    @staticmethod
    def _reject(retry_after):

        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts",
            headers={
                "Retry-After": str(retry_after)
            }
        )


class StatusRateLimiter(RegistrationRateLimiter):

    ACCOUNT_LIMIT = 12
    IP_LIMIT = 240


submission_limiter = RegistrationRateLimiter()
status_limiter = StatusRateLimiter()


registration_bearer = HTTPBearer(
    scheme_name="RegistrationBearer",
    auto_error=False
)


def get_registration_bearer(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        registration_bearer
    )
):

    if credentials is None:

        raise HTTPException(
            401,
            "Registration credential required",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    token = credentials.credentials

    validate_registration_token(token)

    return token


def client_ip(request: Request):

    return (
        request.client.host
        if request.client
        else "unknown"
    )


@router.post(
    "/agent/registration-requests",
    response_model=RegistrationStatusResponse,
    status_code=201
)
def create_registration_request(
    request: RegistrationRequestCreate,
    http_request: Request,
    response: Response,
    token: str = Depends(get_registration_bearer),
    db: Session = Depends(get_db)
):

    response.headers["Cache-Control"] = "no-store"

    submission_limiter.check(
        email=str(request.device_id),
        ip_address=client_ip(http_request)
    )

    return submit_registration(
        db,
        request,
        token
    )


@router.post(
    "/agent/registration-requests/status",
    response_model=RegistrationStatusResponse
)
def registration_status(
    http_request: Request,
    response: Response,
    token: str = Depends(get_registration_bearer),
    db: Session = Depends(get_db)
):

    response.headers["Cache-Control"] = "no-store"

    status_limiter.check(
        email=hash_token(token),
        ip_address=client_ip(http_request)
    )

    return get_registration_status(
        db,
        token
    )


@router.get(
    "/registration-requests",
    response_model=RegistrationRequestPage
)
def registrations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: RegistrationStatus | None = None,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    return list_registration_requests(
        db,
        page,
        page_size,
        status
    )


@router.post(
    "/registration-requests/{registration_id}/decision",
    response_model=RegistrationRequestResponse
)
def registration_decision(
    registration_id: UUID,
    decision: RegistrationDecision,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    return decide_registration(
        db,
        registration_id,
        decision,
        actor
    )
