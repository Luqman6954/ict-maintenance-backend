from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    AwareDatetime,
    StrictBool,
    model_validator,
    field_serializer
)

from app.schemas.user import AuditEntryResponse


IncidentSeverity = Literal[
    "LOW", "MEDIUM", "HIGH", "CRITICAL"
]

IncidentStatus = Literal[
    "OPEN", "IN_PROGRESS", "RESOLVED"
]

IncidentCategory = Literal[
    "HARDWARE",
    "SOFTWARE",
    "NETWORK",
    "STORAGE",
    "POWER",
    "PERFORMANCE",
    "OTHER"
]

Title = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200
    )
]

Description = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=5000
    )
]


class IncidentCreate(BaseModel):

    asset_id: UUID
    title: Title
    symptoms: Description
    category: IncidentCategory
    severity: IncidentSeverity
    system_event_id: UUID | None = None
    alert_id: UUID | None = None
    reported_at: AwareDatetime | None = None

    model_config = ConfigDict(extra="forbid")


class IncidentUpdate(BaseModel):

    title: Title | None = None
    symptoms: Description | None = None
    category: IncidentCategory | None = None
    severity: IncidentSeverity | None = None
    status: Literal["OPEN", "IN_PROGRESS"] | None = None
    system_event_id: UUID | None = None
    alert_id: UUID | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field is required")

        for field in self.model_fields_set:
            if field not in ("system_event_id", "alert_id"):

                if getattr(self, field) is None:
                    raise ValueError(f"{field} cannot be null")

        return self


class IncidentResolve(BaseModel):

    diagnosis: Description
    resolution_action: Description
    resolution_outcome: Description
    fault_confirmed: StrictBool

    model_config = ConfigDict(extra="forbid")


class IncidentResponse(BaseModel):

    id: UUID
    asset_id: UUID
    reported_by: UUID
    system_event_id: UUID | None
    alert_id: UUID | None
    title: str
    symptoms: str
    category: IncidentCategory
    severity: IncidentSeverity
    status: IncidentStatus
    reported_at: datetime

    diagnosis: str | None
    resolution_action: str | None
    resolution_outcome: str | None
    fault_confirmed: bool | None

    resolved_by: UUID | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer(
        "reported_at",
        "resolved_at",
        "created_at",
        "updated_at",
        when_used="json"
    )
    def serialize_timestamp(self, value):

        if value is None:
            return None

        return value.astimezone(timezone.utc).isoformat()


class IncidentDetail(IncidentResponse):

    audit_logs: list[AuditEntryResponse]


class IncidentPage(BaseModel):

    items: list[IncidentResponse]
    page: int
    page_size: int
    total: int
