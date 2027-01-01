from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.user import User
from app.models.risk_assessment import RiskAssessment
from app.models.risk_alert import RiskAlert
from app.models.audit_log import AuditLog

from app.schemas.risk import (
    AssetRiskResponse,
    RiskAssessmentResponse,
    AlertResponse,
    AlertDetail,
    AlertPage,
    AlertDismissRequest
)

from app.schemas.user import AuditEntryResponse
from app.services.audit_service import record_audit


def get_asset_risk(
    db: Session,
    asset_id: UUID
):

    asset = db.get(Asset, asset_id)

    if asset is None:
        raise HTTPException(404, "Asset not found")

    assessment = db.scalar(
        select(RiskAssessment)
        .where(
            RiskAssessment.asset_id == asset_id
        )
        .order_by(
            RiskAssessment.assessed_at.desc(),
            RiskAssessment.id
        )
        .limit(1)
    )

    if assessment is None:

        return AssetRiskResponse(
            asset_id=asset_id,
            risk_level="UNKNOWN",
            assessment_status=(
                "RETIRED"
                if asset.status == "RETIRED"
                else "MISSING"
            )
        )

    age = max(
        0,
        int(
            (
                datetime.now(timezone.utc)
                - assessment.assessed_at
            ).total_seconds()
        )
    )

    status = "AVAILABLE"

    if asset.status == "RETIRED":
        status = "RETIRED"

    elif age > 120:
        status = "STALE"

    return AssetRiskResponse(
        asset_id=asset_id,
        risk_level=(
            assessment.risk_level
            if status == "AVAILABLE"
            else "UNKNOWN"
        ),
        assessment_status=status,
        age_seconds=age,
        assessment=RiskAssessmentResponse.model_validate(
            assessment
        )
    )


def list_alerts(
    db: Session,
    page: int,
    page_size: int,
    asset_id: UUID | None = None,
    status: str | None = None,
    risk_level: str | None = None
):

    filters = []

    if asset_id:
        filters.append(RiskAlert.asset_id == asset_id)

    if status:
        filters.append(RiskAlert.status == status)

    if risk_level:
        filters.append(RiskAlert.risk_level == risk_level)

    total = db.scalar(
        select(func.count())
        .select_from(RiskAlert)
        .where(*filters)
    )

    alerts = db.scalars(
        select(RiskAlert)
        .where(*filters)
        .order_by(
            RiskAlert.opened_at.desc(),
            RiskAlert.id
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return AlertPage(
        items=[
            AlertResponse.model_validate(alert)
            for alert in alerts
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def get_alert(
    db: Session,
    alert_id: UUID,
    lock: bool = False
):

    alert = db.get(RiskAlert, alert_id)

    if alert is None:
        raise HTTPException(404, "Alert not found")

    if lock:

        db.get(
            Asset,
            alert.asset_id,
            with_for_update=True,
            populate_existing=True
        )

        alert = db.get(
            RiskAlert,
            alert.id,
            with_for_update=True,
            populate_existing=True
        )

    return alert


def get_alert_details(
    db: Session,
    alert_id: UUID
):

    alert = get_alert(db, alert_id)

    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity_type == "ALERT",
            AuditLog.entity_id == alert.id
        )
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id
        )
        .limit(50)
    ).all()

    return AlertDetail(
        **AlertResponse.model_validate(alert).model_dump(),
        audit_logs=[
            AuditEntryResponse.model_validate(log)
            for log in logs
        ]
    )


def acknowledge_alert(
    db: Session,
    alert_id: UUID,
    actor: User
):

    alert = get_alert(db, alert_id, lock=True)

    if alert.status == "ACKNOWLEDGED":
        return alert

    if alert.status != "OPEN":
        raise HTTPException(
            409,
            "Only open alerts can be acknowledged"
        )

    alert.status = "ACKNOWLEDGED"
    alert.acknowledged_by = actor.id
    alert.acknowledged_at = datetime.now(timezone.utc)

    record_audit(
        db=db,
        actor_id=actor.id,
        action="ALERT_ACKNOWLEDGED",
        entity_type="ALERT",
        entity_id=alert.id
    )

    db.commit()

    return alert


def dismiss_alert(
    db: Session,
    alert_id: UUID,
    request: AlertDismissRequest,
    actor: User
):

    alert = get_alert(db, alert_id, lock=True)

    if alert.status not in (
        "OPEN", "ACKNOWLEDGED"
    ):

        raise HTTPException(
            409,
            "Alert cannot be dismissed in its current state"
        )

    alert.status = "DISMISSED"
    alert.dismissal_reason = request.reason
    alert.dismissed_by = actor.id
    alert.dismissed_at = datetime.now(timezone.utc)

    record_audit(
        db=db,
        actor_id=actor.id,
        action="ALERT_DISMISSED",
        entity_type="ALERT",
        entity_id=alert.id
    )

    db.commit()

    return alert
