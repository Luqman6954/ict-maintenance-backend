from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.agent import (
    EnrollmentResponse,
    AgentResponse,
    AgentPage,
    AgentStatus
)
from app.services.agent_service import (
    issue_enrollment,
    list_agents,
    revoke_agent
)


router = APIRouter(tags=["Agent Management"])


@router.post(
    "/assets/{asset_id}/enrollments",
    response_model=EnrollmentResponse,
    status_code=201
)
def create_enrollment(
    asset_id: UUID,
    response: Response,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    response.headers["Cache-Control"] = "no-store"

    return issue_enrollment(db, asset_id, actor)


@router.get("/agents", response_model=AgentPage)
def agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: AgentStatus | None = None,
    asset_id: UUID | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return list_agents(
        db, page, page_size, status, asset_id
    )


@router.post(
    "/agents/{agent_id}/revoke",
    response_model=AgentResponse
)
def revoke(
    agent_id: UUID,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return revoke_agent(db, agent_id, actor)


from app.api.agent_dependencies import get_device_bearer

from app.schemas.agent import (
    AgentRegisterRequest,
    AgentRegisterResponse
)

from app.services.agent_service import register_agent


@router.post(
    "/agent/register",
    response_model=AgentRegisterResponse,
    response_model_exclude_none=True
)
def register_device(
    request: AgentRegisterRequest,
    response: Response,
    bearer_token: str = Depends(get_device_bearer),
    db: Session = Depends(get_db)
):

    response.headers["Cache-Control"] = "no-store"

    return register_agent(db, request, bearer_token)


from app.api.agent_dependencies import get_current_agent
from app.models.agent import Agent
from app.schemas.agent import HeartbeatRequest
from app.services.agent_service import process_heartbeat


@router.post("/agent/heartbeat")
def heartbeat(
    request: HeartbeatRequest,
    agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db)
):

    return process_heartbeat(db, agent, request)
