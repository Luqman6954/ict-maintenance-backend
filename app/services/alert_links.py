from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.risk_alert import RiskAlert


def validate_alert(
    db: Session,
    asset_id: UUID,
    alert_id: UUID | None
):

    if alert_id is None:
        return

    alert = db.get(RiskAlert, alert_id)

    if alert is None or alert.asset_id != asset_id:

        raise HTTPException(
            422,
            "Risk alert does not belong to this asset"
        )
