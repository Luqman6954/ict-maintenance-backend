from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    AwareDatetime,
    StrictBool,
    model_validator,
    field_serializer
)

from app.schemas.incident import Title, Description
from app.schemas.user import AuditEntryResponse


TaskPriority = Literal[
    "LOW", "MEDIUM", "HIGH", "CRITICAL"
]

TaskStatus = Literal[
    "PENDING",
    "IN_PROGRESS",
    "COMPLETED",
    "CANCELLED"
]


class TaskCreate(BaseModel):

    asset_id: UUID
    incident_id: UUID | None = None
    alert_id: UUID | None = None
    assigned_to: UUID
    title: Title
    description: Description
    priority: TaskPriority
    due_at: AwareDatetime

    model_config = ConfigDict(extra="forbid")


class TaskUpdate(BaseModel):

    incident_id: UUID | None = None
    alert_id: UUID | None = None
    assigned_to: UUID | None = None
    title: Title | None = None
    description: Description | None = None
    priority: TaskPriority | None = None
    due_at: AwareDatetime | None = None
    status: Literal[
        "PENDING", "IN_PROGRESS", "CANCELLED"
    ] | None = None

    cancellation_reason: Description | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field is required")

        for field in self.model_fields_set:
            if field not in (
                "incident_id", "alert_id", "cancellation_reason"
            ):
                if getattr(self, field) is None:
                    raise ValueError(f"{field} cannot be null")

        if (
            self.status == "CANCELLED"
            and not self.cancellation_reason
        ):
            raise ValueError("Cancellation reason is required")

        if (
            "cancellation_reason" in self.model_fields_set
            and self.status != "CANCELLED"
        ):
            raise ValueError(
                "Cancellation reason requires CANCELLED status"
            )

        return self


class TaskComplete(BaseModel):

    diagnosed_fault: Description
    actions_taken: Description
    confirmed_outcome: Description
    fault_confirmed: StrictBool

    model_config = ConfigDict(extra="forbid")


class TaskResponse(BaseModel):

    id: UUID
    asset_id: UUID
    incident_id: UUID | None
    alert_id: UUID | None
    created_by: UUID
    assigned_to: UUID

    title: str
    description: str
    priority: TaskPriority
    status: TaskStatus
    due_at: datetime

    diagnosed_fault: str | None
    actions_taken: str | None
    confirmed_outcome: str | None
    fault_confirmed: bool | None

    completed_by: UUID | None
    completed_at: datetime | None

    cancellation_reason: str | None
    cancelled_by: UUID | None
    cancelled_at: datetime | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer(
        "due_at",
        "completed_at",
        "cancelled_at",
        "created_at",
        "updated_at",
        when_used="json"
    )
    def serialize_datetime(self, value):

        if value is None:
            return None

        return value.astimezone(timezone.utc).isoformat()


class TaskDetail(TaskResponse):

    audit_logs: list[AuditEntryResponse]


class TaskPage(BaseModel):

    items: list[TaskResponse]
    page: int
    page_size: int
    total: int
