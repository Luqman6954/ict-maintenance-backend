from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class UserResponse(BaseModel):

    id: UUID
    full_name: str
    email: EmailStr
    role: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, SecretStr, StringConstraints, model_validator


UserRole = Literal["ADMIN", "TECHNICIAN"]

FullName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=150
    )
]


class UserCreate(BaseModel):

    full_name: FullName
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)
    role: UserRole = "TECHNICIAN"

    model_config = ConfigDict(extra="forbid")


class UserUpdate(BaseModel):

    full_name: FullName | None = None
    role: UserRole | None = None
    is_active: bool | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field is required")

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class StaffDirectoryEntry(BaseModel):

    id: UUID
    full_name: str

    model_config = ConfigDict(from_attributes=True)


class UserPage(BaseModel):

    items: list[UserResponse]
    page: int
    page_size: int
    total: int


class StaffDirectoryPage(BaseModel):

    items: list[StaffDirectoryEntry]
    page: int
    page_size: int
    total: int


class AuditEntryResponse(BaseModel):

    id: UUID
    actor_id: UUID
    action: str
    details: dict
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserDetail(UserResponse):

    audit_logs: list[AuditEntryResponse]
