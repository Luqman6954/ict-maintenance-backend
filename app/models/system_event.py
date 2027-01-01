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
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SystemEvent(Base):

    __tablename__ = "system_events"

    __table_args__ = (
        UniqueConstraint(
            "agent_id",
            "event_id",
            name="uq_agent_system_event"
        ),
        CheckConstraint(
            "severity IN ('INFO', 'WARNING', 'ERROR', 'CRITICAL')",
            name="ck_event_severity"
        ),
        Index(
            "ix_events_agent_occurred_at",
            "agent_id",
            "occurred_at"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    agent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agents.id", ondelete="RESTRICT")
    )

    event_id: Mapped[uuid.UUID] = mapped_column()

    event_code: Mapped[str] = mapped_column(
        String(100)
    )

    source: Mapped[str] = mapped_column(
        String(150)
    )

    severity: Mapped[str] = mapped_column(
        String(20)
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
