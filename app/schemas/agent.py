from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, AwareDatetime


AgentStatus = Literal[
    "ONLINE",
    "STALE",
    "OFFLINE",
    "REVOKED"
]


class EnrollmentResponse(BaseModel):

    asset_id: UUID
    enrollment_code: str
    expires_at: datetime


class AgentRegisterRequest(BaseModel):

    device_id: UUID
    computer_name: str = Field(min_length=1, max_length=150)
    operating_system: str = Field(min_length=1, max_length=100)
    os_version: str = Field(min_length=1, max_length=500)
    architecture: str = Field(min_length=1, max_length=50)
    agent_version: str = Field(min_length=1, max_length=50)


class AgentRegisterResponse(BaseModel):

    status: str = "success"
    agent_id: UUID
    asset_id: UUID
    device_token: str | None = None


class HeartbeatRequest(BaseModel):

    device_id: UUID
    agent_status: Literal["running"]
    timestamp: AwareDatetime


class AgentResponse(BaseModel):

    id: UUID
    device_id: UUID
    asset_id: UUID
    hostname: str
    operating_system: str
    os_version: str
    architecture: str
    agent_version: str | None
    last_seen_at: datetime | None
    enrolled_at: datetime
    revoked_at: datetime | None
    status: AgentStatus


class AgentPage(BaseModel):

    items: list[AgentResponse]
    page: int
    page_size: int
    total: int
