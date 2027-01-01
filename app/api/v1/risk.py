from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User

from app.schemas.risk import (
    AssetRiskResponse,
    AlertResponse,
    AlertDetail,
    AlertPage,
    AlertStatus,
    AlertDismissRequest
)

from app.services.risk_service import (
    get_asset_risk,
    list_alerts,
    get_alert_details,
    acknowledge_alert,
    dismiss_alert
)


router = APIRouter(tags=["Risk Analytics and Alerts"])


@router.get(
    "/assets/{asset_id}/risk",
    response_model=AssetRiskResponse
)
def asset_risk(
    asset_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_asset_risk(db, asset_id)


@router.get("/alerts", response_model=AlertPage)
def alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    asset_id: UUID | None = None,
    status: AlertStatus | None = None,
    risk_level: Literal["MEDIUM", "HIGH"] | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return list_alerts(
        db, page, page_size,
        asset_id, status, risk_level
    )


@router.get(
    "/alerts/{alert_id}",
    response_model=AlertDetail
)
def alert_details(
    alert_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_alert_details(db, alert_id)


@router.post(
    "/alerts/{alert_id}/acknowledge",
    response_model=AlertResponse
)
def acknowledge(
    alert_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return acknowledge_alert(db, alert_id, actor)


@router.post(
    "/alerts/{alert_id}/dismiss",
    response_model=AlertResponse
)
def dismiss(
    alert_id: UUID,
    request: AlertDismissRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return dismiss_alert(
        db, alert_id, request, actor
    )
