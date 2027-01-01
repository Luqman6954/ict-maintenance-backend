from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User

from app.services.report_service import (
    get_dashboard_overview,
    get_maintenance_report,
    get_monitoring_report,
    get_analytics_report
)


router = APIRouter(tags=["Dashboard and Reports"])


@router.get("/dashboard/overview")
def dashboard(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_dashboard_overview(db)


@router.get("/reports/maintenance")
def maintenance_report(
    asset_id: UUID | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    fault_confirmed: bool | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_maintenance_report(
        db, asset_id, start, end, fault_confirmed
    )


@router.get("/reports/monitoring")
def monitoring_report(
    asset_id: UUID | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_monitoring_report(
        db, asset_id, start, end
    )


@router.get("/reports/analytics")
def analytics_report(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_analytics_report(db)
