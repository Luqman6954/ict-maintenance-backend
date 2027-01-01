from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.agent import Agent
from app.models.incident import Incident
from app.models.system_event import SystemEvent
from app.models.audit_log import AuditLog
from app.models.user import User

from app.schemas.incident import (
    IncidentCreate,
    IncidentUpdate,
    IncidentResolve,
    IncidentResponse,
    IncidentDetail,
    IncidentPage
)

from app.schemas.user import AuditEntryResponse
from app.services.audit_service import record_audit
from app.services.alert_links import validate_alert


def validate_system_event(
    db: Session,
    asset_id: UUID,
    event_id: UUID | None
):

    if event_id is None:
        return

    event = db.scalar(
        select(SystemEvent)
        .join(Agent, Agent.id == SystemEvent.agent_id)
        .where(
            SystemEvent.id == event_id,
            Agent.asset_id == asset_id
        )
    )

    if event is None:
        raise HTTPException(
            422,
            "System event does not belong to this asset"
        )


def create_incident(
    db: Session,
    request: IncidentCreate,
    actor: User
):

    asset = db.get(
        Asset,
        request.asset_id,
        with_for_update=True,
        populate_existing=True
    )

    if asset is None:
        raise HTTPException(404, "Asset not found")

    if asset.status == "RETIRED":
        raise HTTPException(409, "Asset is retired")

    validate_system_event(
        db, asset.id, request.system_event_id
    )

    validate_alert(db, asset.id, request.alert_id)

    now = datetime.now(timezone.utc)

    reported_at = (
        request.reported_at.astimezone(timezone.utc)
        if request.reported_at
        else now
    )

    if reported_at > now:
        raise HTTPException(
            422,
            "Incident cannot be reported in the future"
        )

    incident = Incident(
        asset_id=asset.id,
        reported_by=actor.id,
        system_event_id=request.system_event_id,
        alert_id=request.alert_id,
        title=request.title,
        symptoms=request.symptoms,
        category=request.category,
        severity=request.severity,
        status="OPEN",
        reported_at=reported_at
    )

    db.add(incident)
    db.flush()

    record_audit(
        db=db,
        actor_id=actor.id,
        action="INCIDENT_CREATED",
        entity_type="INCIDENT",
        entity_id=incident.id,
        details={
            "asset_id": str(asset.id),
            "category": incident.category,
            "severity": incident.severity
        }
    )

    db.commit()

    return incident


def list_incidents(
    db: Session,
    page: int,
    page_size: int,
    asset_id: UUID | None = None,
    status: str | None = None,
    severity: str | None = None,
    category: str | None = None,
    search: str | None = None
):

    filters = []

    if asset_id:
        filters.append(Incident.asset_id == asset_id)

    if status:
        filters.append(Incident.status == status)

    if severity:
        filters.append(Incident.severity == severity)

    if category:
        filters.append(Incident.category == category)

    if search:
        filters.append(
            or_(
                Incident.title.icontains(
                    search, autoescape=True
                ),
                Incident.symptoms.icontains(
                    search, autoescape=True
                )
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(Incident)
        .where(*filters)
    )

    incidents = db.scalars(
        select(Incident)
        .where(*filters)
        .order_by(
            Incident.reported_at.desc(),
            Incident.id
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return IncidentPage(
        items=[
            IncidentResponse.model_validate(incident)
            for incident in incidents
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def get_incident(
    db: Session,
    incident_id: UUID,
    lock: bool = False
):

    incident = db.get(
        Incident,
        incident_id,
        with_for_update=True if lock else None,
        populate_existing=lock
    )

    if incident is None:
        raise HTTPException(404, "Incident not found")

    return incident


def get_incident_details(
    db: Session,
    incident_id: UUID
):

    incident = get_incident(db, incident_id)

    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity_type == "INCIDENT",
            AuditLog.entity_id == incident_id
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(50)
    ).all()

    return IncidentDetail(
        **IncidentResponse.model_validate(incident).model_dump(),
        audit_logs=[
            AuditEntryResponse.model_validate(log)
            for log in logs
        ]
    )


def update_incident(
    db: Session,
    incident_id: UUID,
    request: IncidentUpdate,
    actor: User
):

    incident = get_incident(
        db, incident_id, lock=True
    )

    if incident.status == "RESOLVED":
        raise HTTPException(
            409,
            "Resolved incidents cannot be modified"
        )

    updates = request.model_dump(exclude_unset=True)

    if (
        incident.status == "IN_PROGRESS"
        and updates.get("status") == "OPEN"
    ):
        raise HTTPException(
            409,
            "Invalid incident status transition"
        )

    if "system_event_id" in updates:
        validate_system_event(
            db,
            incident.asset_id,
            updates["system_event_id"]
        )

    if "alert_id" in updates:
        validate_alert(
            db, incident.asset_id, updates["alert_id"]
        )

    changes = {
        field: value
        for field, value in updates.items()
        if getattr(incident, field) != value
    }

    if not changes:
        return incident

    old_status = incident.status

    for field, value in changes.items():
        setattr(incident, field, value)

    record_audit(
        db=db,
        actor_id=actor.id,
        action="INCIDENT_UPDATED",
        entity_type="INCIDENT",
        entity_id=incident.id,
        details={
            "changed_fields": list(changes),
            "previous_status": old_status,
            "current_status": incident.status
        }
    )

    db.commit()

    return incident


def resolve_incident(
    db: Session,
    incident_id: UUID,
    request: IncidentResolve,
    actor: User
):

    incident = get_incident(
        db, incident_id, lock=True
    )

    if incident.status != "IN_PROGRESS":
        raise HTTPException(
            409,
            "Only in-progress incidents can be resolved"
        )

    incident.diagnosis = request.diagnosis
    incident.resolution_action = request.resolution_action
    incident.resolution_outcome = request.resolution_outcome
    incident.fault_confirmed = request.fault_confirmed

    incident.resolved_at = datetime.now(timezone.utc)
    incident.resolved_by = actor.id
    incident.status = "RESOLVED"

    record_audit(
        db=db,
        actor_id=actor.id,
        action="INCIDENT_RESOLVED",
        entity_type="INCIDENT",
        entity_id=incident.id,
        details={
            "fault_confirmed": incident.fault_confirmed,
            "status": incident.status
        }
    )

    db.commit()

    return incident
