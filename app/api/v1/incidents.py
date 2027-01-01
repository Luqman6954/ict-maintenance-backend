from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User

from app.schemas.incident import (
    IncidentCreate,
    IncidentUpdate,
    IncidentResolve,
    IncidentResponse,
    IncidentDetail,
    IncidentPage,
    IncidentStatus,
    IncidentSeverity,
    IncidentCategory
)

from app.services.incident_service import (
    create_incident,
    list_incidents,
    get_incident_details,
    update_incident,
    resolve_incident
)


router = APIRouter(
    prefix="/incidents",
    tags=["Incident Management"]
)


@router.get("", response_model=IncidentPage)
def incidents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    asset_id: UUID | None = None,
    status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
    category: IncidentCategory | None = None,
    search: str | None = Query(None, max_length=200),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return list_incidents(
        db, page, page_size, asset_id,
        status, severity, category, search
    )


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=201
)
def report_incident(
    request: IncidentCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return create_incident(db, request, actor)


@router.get(
    "/{incident_id}",
    response_model=IncidentDetail
)
def incident_details(
    incident_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_incident_details(db, incident_id)


@router.patch(
    "/{incident_id}",
    response_model=IncidentResponse
)
def edit_incident(
    incident_id: UUID,
    request: IncidentUpdate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return update_incident(
        db, incident_id, request, actor
    )


@router.post(
    "/{incident_id}/resolve",
    response_model=IncidentResponse
)
def resolve(
    incident_id: UUID,
    request: IncidentResolve,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return resolve_incident(
        db, incident_id, request, actor
    )
