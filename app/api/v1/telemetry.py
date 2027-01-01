from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.agent_dependencies import get_current_agent
from app.db.session import get_db
from app.models.agent import Agent
from app.schemas.telemetry import TelemetryRequest
from app.services.telemetry_service import ingest_telemetry


router = APIRouter(tags=["Telemetry"])


@router.post("/telemetry")
def receive_telemetry(
    request: TelemetryRequest,
    agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db)
):

    return ingest_telemetry(db, agent, request)


from uuid import UUID
from typing import Literal

from fastapi import Query
from pydantic import AwareDatetime

from app.api.dependencies import get_current_user
from app.models.user import User

from app.schemas.telemetry import (
    LatestTelemetryResponse,
    TelemetryPage,
    SystemEventPage
)

from app.services.telemetry_service import (
    get_latest_telemetry,
    get_telemetry_history,
    get_system_events
)


@router.get(
    "/assets/{asset_id}/telemetry/latest",
    response_model=LatestTelemetryResponse
)
def latest_telemetry(
    asset_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_latest_telemetry(db, asset_id)


@router.get(
    "/assets/{asset_id}/telemetry",
    response_model=TelemetryPage
)
def telemetry_history(
    asset_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    telemetry_type: Literal["fast", "health"] | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_telemetry_history(
        db, asset_id, page, page_size,
        telemetry_type, start, end
    )


@router.get(
    "/assets/{asset_id}/events",
    response_model=SystemEventPage
)
def system_events(
    asset_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    severity: Literal[
        "INFO", "WARNING", "ERROR", "CRITICAL"
    ] | None = None,
    source: str | None = Query(None, max_length=150),
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_system_events(
        db, asset_id, page, page_size,
        severity, source, start, end
    )
