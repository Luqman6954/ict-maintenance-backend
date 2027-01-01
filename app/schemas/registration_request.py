import re

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator
)

from app.schemas.agent import AgentRegisterRequest


RegistrationStatus = Literal[
    "PENDING",
    "APPROVED",
    "REJECTED",
    "EXPIRED"
]


class RegistrationRequestCreate(AgentRegisterRequest):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    device_name: str = Field(
        min_length=1,
        max_length=150
    )

    location: str = Field(
        min_length=1,
        max_length=150
    )

    manufacturer: str | None = Field(
        default=None,
        max_length=100
    )

    model: str | None = Field(
        default=None,
        max_length=100
    )

    processor: str | None = Field(
        default=None,
        max_length=250
    )

    ram_gb: float | None = Field(
        default=None,
        gt=0,
        le=16384
    )

    device_token: SecretStr

    @field_validator("device_token")
    @classmethod
    def validate_device_token(cls, value):

        token = value.get_secret_value()

        if not re.fullmatch(r"[A-Za-z0-9_-]{64}", token):
            raise ValueError(
                "Invalid device credential format"
            )

        return value


class RegistrationStatusResponse(BaseModel):

    id: UUID
    status: RegistrationStatus
    expires_at: datetime

    asset_id: UUID | None = None
    agent_id: UUID | None = None

    decision_reason: str | None = None


class RegistrationRequestResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    device_id: UUID

    device_name: str
    computer_name: str
    location: str

    manufacturer: str | None
    model: str | None
    processor: str | None
    ram_gb: float | None

    operating_system: str
    os_version: str
    architecture: str
    agent_version: str

    status: RegistrationStatus

    asset_id: UUID | None
    agent_id: UUID | None

    decided_by: UUID | None
    decision_reason: str | None
    decided_at: datetime | None

    expires_at: datetime
    created_at: datetime


class RegistrationRequestPage(BaseModel):

    items: list[RegistrationRequestResponse]

    page: int
    page_size: int
    total: int


class RegistrationDecision(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    decision: Literal["APPROVED", "REJECTED"]

    asset_tag: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    asset_id: UUID | None = None

    reason: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000
    )

    @model_validator(mode="after")
    def validate_decision(self):

        if self.decision == "APPROVED":

            if (self.asset_tag is None) == (self.asset_id is None):
                raise ValueError(
                    "Provide either a new asset tag "
                    "or an existing asset ID"
                )

        elif self.decision == "REJECTED":

            if not self.reason:
                raise ValueError(
                    "Rejection reason is required"
                )

            if self.asset_tag or self.asset_id:
                raise ValueError(
                    "Rejected requests cannot be assigned to assets"
                )

        return self
