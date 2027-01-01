from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    field_serializer
)

from app.schemas.incident import Description
from app.schemas.user import AuditEntryResponse


RiskLevel = Literal[
    "LOW", "MEDIUM", "HIGH", "UNKNOWN"
]

AlertStatus = Literal[
    "OPEN",
    "ACKNOWLEDGED",
    "DISMISSED",
    "CLEARED"
]


class RiskAssessmentResponse(BaseModel):

    id: UUID
    asset_id: UUID
    risk_level: RiskLevel
    method: str
    method_version: str
    reasons: list[dict]
    coverage: dict
    observation_start: datetime
    observation_end: datetime
    assessed_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer(
        "observation_start",
        "observation_end",
        "assessed_at",
        when_used="json"
    )
    def serialize_datetime(self, value):
        return value.astimezone(timezone.utc).isoformat()


class AssetRiskResponse(BaseModel):

    asset_id: UUID
    risk_level: RiskLevel
    assessment_status: Literal[
        "AVAILABLE", "STALE", "MISSING", "RETIRED"
    ]
    age_seconds: int | None = None
    assessment: RiskAssessmentResponse | None = None


class AlertResponse(BaseModel):

    id: UUID
    asset_id: UUID
    opened_assessment_id: UUID
    latest_assessment_id: UUID

    reason_code: str
    risk_level: Literal["MEDIUM", "HIGH"]
    title: str
    explanation: str
    recommendation: str
    evidence: dict
    status: AlertStatus

    opened_at: datetime
    last_detected_at: datetime

    acknowledged_by: UUID | None
    acknowledged_at: datetime | None

    dismissed_by: UUID | None
    dismissed_at: datetime | None
    dismissal_reason: str | None

    cleared_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @field_serializer(
        "opened_at",
        "last_detected_at",
        "acknowledged_at",
        "dismissed_at",
        "cleared_at",
        when_used="json"
    )
    def serialize_datetime(self, value):

        if value is None:
            return None

        return value.astimezone(timezone.utc).isoformat()


class AlertDetail(AlertResponse):

    audit_logs: list[AuditEntryResponse]


class AlertDismissRequest(BaseModel):

    reason: Description

    model_config = ConfigDict(extra="forbid")


class AlertPage(BaseModel):

    items: list[AlertResponse]
    page: int
    page_size: int
    total: int
