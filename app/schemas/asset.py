from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator
)

from app.schemas.user import AuditEntryResponse


AssetStatus = Literal[
    "ACTIVE",
    "UNDER_MAINTENANCE",
    "RETIRED"
]

ShortText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100
    )
]

LongText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=150
    )
]


class AssetCreate(BaseModel):

    asset_tag: ShortText
    name: LongText
    manufacturer: ShortText | None = None
    model: ShortText | None = None
    serial_number: ShortText | None = None
    location: LongText
    operating_system: ShortText | None = None

    model_config = ConfigDict(extra="forbid")


class AssetUpdate(BaseModel):

    name: LongText | None = None
    manufacturer: ShortText | None = None
    model: ShortText | None = None
    serial_number: ShortText | None = None
    location: LongText | None = None
    operating_system: ShortText | None = None
    status: AssetStatus | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field is required")

        for field in ("name", "location", "status"):
            if field in self.model_fields_set:
                if getattr(self, field) is None:
                    raise ValueError(f"{field} cannot be null")

        return self


class AssetResponse(BaseModel):

    id: UUID
    asset_tag: str
    name: str
    manufacturer: str | None
    model: str | None
    serial_number: str | None
    location: str
    operating_system: str | None
    status: AssetStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssetPage(BaseModel):

    items: list[AssetResponse]
    page: int
    page_size: int
    total: int


class AgentHistoryEntry(BaseModel):

    id: UUID
    hostname: str
    agent_version: str | None
    enrolled_at: datetime
    last_seen_at: datetime | None
    revoked_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


from app.schemas.telemetry import (
    LatestTelemetryResponse,
    SystemEventResponse
)

from app.schemas.incident import IncidentResponse
from app.schemas.maintenance_task import TaskResponse
from app.schemas.risk import AlertResponse, AssetRiskResponse


class AssetHistoryResponse(BaseModel):

    asset_id: UUID
    agents: list[AgentHistoryEntry]
    audit_logs: list[AuditEntryResponse]

    latest_telemetry: LatestTelemetryResponse
    risk: AssetRiskResponse
    recent_events: list[SystemEventResponse]
    recent_incidents: list[IncidentResponse]
    recent_tasks: list[TaskResponse]
    recent_alerts: list[AlertResponse]
