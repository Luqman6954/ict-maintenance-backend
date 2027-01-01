import uuid

from datetime import datetime
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RegistrationRequest(Base):

    __tablename__ = "registration_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED')",
            name="ck_registration_request_status"
        ),
        CheckConstraint(
            """
            (
                status = 'APPROVED'
                AND asset_id IS NOT NULL
                AND agent_id IS NOT NULL
                AND decided_by IS NOT NULL
                AND decided_at IS NOT NULL
            )
            OR
            (
                status = 'REJECTED'
                AND asset_id IS NULL
                AND agent_id IS NULL
                AND decided_by IS NOT NULL
                AND decided_at IS NOT NULL
                AND decision_reason IS NOT NULL
            )
            OR
            (
                status IN ('PENDING', 'EXPIRED')
                AND asset_id IS NULL
                AND agent_id IS NULL
                AND decided_by IS NULL
                AND decided_at IS NULL
            )
            """,
            name="ck_registration_request_decision"
        ),
        Index(
            "uq_registration_pending_device",
            "device_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'")
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        index=True
    )

    device_name: Mapped[str] = mapped_column(String(150))

    computer_name: Mapped[str] = mapped_column(String(150))

    location: Mapped[str] = mapped_column(String(150))

    manufacturer: Mapped[str | None] = mapped_column(String(100))

    model: Mapped[str | None] = mapped_column(String(100))

    processor: Mapped[str | None] = mapped_column(String(250))

    ram_gb: Mapped[float | None] = mapped_column(Float)

    operating_system: Mapped[str] = mapped_column(String(100))

    os_version: Mapped[str] = mapped_column(String(500))

    architecture: Mapped[str] = mapped_column(String(50))

    agent_version: Mapped[str] = mapped_column(String(50))

    request_token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True
    )

    device_token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        index=True
    )

    asset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT")
    )

    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agents.id", ondelete="RESTRICT")
    )

    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    decision_reason: Mapped[str | None] = mapped_column(Text)

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
