
from app.services.telemetry_service import (
    get_latest_telemetry, get_system_events
)
from app.services.incident_service import list_incidents
from app.services.maintenance_task_service import list_tasks
from app.services.risk_service import (
    get_asset_risk, list_alerts
)

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.agent import Agent
from app.models.enrollment import EnrollmentCredential
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.asset import (
    AssetCreate,
    AssetUpdate,
    AssetResponse,
    AssetPage,
    AssetHistoryResponse,
    AgentHistoryEntry
)
from app.schemas.user import AuditEntryResponse
from app.services.audit_service import record_audit


def create_asset(
    db: Session,
    request: AssetCreate,
    actor: User
) -> Asset:

    existing = db.scalar(
        select(Asset).where(
            Asset.asset_tag == request.asset_tag
        )
    )

    if existing:
        raise HTTPException(409, "Asset tag already exists")

    asset = Asset(
        **request.model_dump(),
        status="ACTIVE"
    )

    try:
        db.add(asset)
        db.flush()

        record_audit(
            db=db,
            actor_id=actor.id,
            action="ASSET_CREATED",
            entity_type="ASSET",
            entity_id=asset.id,
            details={"asset_tag": asset.asset_tag}
        )

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                409,
                "Asset tag already exists"
            ) from exc

        raise

    return asset


def list_assets(
    db: Session,
    page: int,
    page_size: int,
    search: str | None = None,
    status: str | None = None
) -> AssetPage:

    filters = []

    if status:
        filters.append(Asset.status == status)

    if search:
        filters.append(
            or_(
                Asset.asset_tag.icontains(search, autoescape=True),
                Asset.name.icontains(search, autoescape=True),
                Asset.location.icontains(search, autoescape=True),
                Asset.serial_number.icontains(search, autoescape=True)
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(Asset)
        .where(*filters)
    )

    assets = db.scalars(
        select(Asset)
        .where(*filters)
        .order_by(Asset.created_at.desc(), Asset.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return AssetPage(
        items=[
            AssetResponse.model_validate(asset)
            for asset in assets
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def get_asset(db: Session, asset_id: UUID) -> Asset:

    asset = db.get(Asset, asset_id)

    if not asset:
        raise HTTPException(404, "Asset not found")

    return asset


def update_asset(
    db: Session,
    asset_id: UUID,
    request: AssetUpdate,
    actor: User
) -> Asset:

    asset = db.get(
        Asset,
        asset_id,
        with_for_update=True,
        populate_existing=True
    )

    if not asset:
        raise HTTPException(404, "Asset not found")

    updates = request.model_dump(exclude_unset=True)

    if (
        asset.status == "RETIRED"
        and updates.get("status", "RETIRED") != "RETIRED"
    ):
        raise HTTPException(
            409,
            "Retired assets cannot be reactivated"
        )

    changes = {
        field: {
            "old": getattr(asset, field),
            "new": value
        }
        for field, value in updates.items()
        if getattr(asset, field) != value
    }

    if not changes:
        return asset

    for field, change in changes.items():
        setattr(asset, field, change["new"])

    if (
        "status" in changes
        and asset.status == "RETIRED"
    ):

        now = datetime.now(timezone.utc)

        db.execute(
            update(Agent)
            .where(
                Agent.asset_id == asset.id,
                Agent.revoked_at.is_(None)
            )
            .values(revoked_at=now)
        )

        db.execute(
            update(EnrollmentCredential)
            .where(
                EnrollmentCredential.asset_id == asset.id,
                EnrollmentCredential.used_at.is_(None),
                EnrollmentCredential.revoked_at.is_(None)
            )
            .values(revoked_at=now)
        )

    record_audit(
        db=db,
        actor_id=actor.id,
        action="ASSET_UPDATED",
        entity_type="ASSET",
        entity_id=asset.id,
        details=changes
    )

    db.commit()

    return asset


def get_asset_history(
    db: Session,
    asset_id: UUID
) -> AssetHistoryResponse:

    asset = get_asset(db, asset_id)

    agents = db.scalars(
        select(Agent)
        .where(Agent.asset_id == asset.id)
        .order_by(Agent.enrolled_at.desc(), Agent.id)
    ).all()

    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity_type == "ASSET",
            AuditLog.entity_id == asset.id
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(100)
    ).all()

    return AssetHistoryResponse(
        asset_id=asset.id,

        latest_telemetry=get_latest_telemetry(
            db, asset.id
        ),

        risk=get_asset_risk(
            db, asset.id
        ),

        recent_events=get_system_events(
            db, asset.id, 1, 20
        ).items,

        recent_incidents=list_incidents(
            db, 1, 20, asset_id=asset.id
        ).items,

        recent_tasks=list_tasks(
            db, 1, 20, asset_id=asset.id
        ).items,

        recent_alerts=list_alerts(
            db, 1, 20, asset_id=asset.id
        ).items,
        agents=[
            AgentHistoryEntry.model_validate(agent)
            for agent in agents
        ],
        audit_logs=[
            AuditEntryResponse.model_validate(log)
            for log in logs
        ]
    )
