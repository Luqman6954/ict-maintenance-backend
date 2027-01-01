import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    Index,
    UniqueConstraint,
    CheckConstraint,
    func
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TelemetrySample(Base):

    __tablename__ = "telemetry_samples"

    __table_args__ = (
        CheckConstraint(
            "telemetry_type IN ('fast', 'health')",
            name="ck_telemetry_type"
        ),
        UniqueConstraint(
            "agent_id",
            "telemetry_type",
            "collected_at",
            name="uq_telemetry_sample"
        ),
        Index(
            "ix_telemetry_agent_collected_at",
            "agent_id",
            "collected_at"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    agent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agents.id", ondelete="RESTRICT")
    )

    telemetry_type: Mapped[str] = mapped_column(
        String(20)
    )

    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    payload: Mapped[dict] = mapped_column(JSONB)
