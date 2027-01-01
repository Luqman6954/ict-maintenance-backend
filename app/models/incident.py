import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    CheckConstraint,
    String,
    Text,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Incident(Base):

    __tablename__ = "incidents"

    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED')",
            name="ck_incidents_status"
        ),

        CheckConstraint(
            "severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_incidents_severity"
        ),

        CheckConstraint(
            """
            (
                status = 'RESOLVED'
                AND resolved_by IS NOT NULL
                AND resolved_at IS NOT NULL
                AND diagnosis IS NOT NULL
                AND resolution_action IS NOT NULL
                AND resolution_outcome IS NOT NULL
                AND fault_confirmed IS NOT NULL
            )
            OR
            (
                status != 'RESOLVED'
                AND resolved_by IS NULL
                AND resolved_at IS NULL
                AND diagnosis IS NULL
                AND resolution_action IS NULL
                AND resolution_outcome IS NULL
                AND fault_confirmed IS NULL
            )
            """,
            name="ck_incidents_resolution"
        ),

        Index(
            "ix_incidents_asset_reported_at",
            "asset_id",
            "reported_at"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT")
    )

    reported_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True
    )

    system_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("system_events.id", ondelete="RESTRICT")
    )

    alert_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("risk_alerts.id", name="fk_incidents_alert_id", ondelete="RESTRICT"),
        index=True
    )

    title: Mapped[str] = mapped_column(String(200))

    symptoms: Mapped[str] = mapped_column(Text)

    category: Mapped[str] = mapped_column(String(50))

    severity: Mapped[str] = mapped_column(String(20))

    status: Mapped[str] = mapped_column(
        String(20),
        default="OPEN",
        index=True
    )

    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    diagnosis: Mapped[str | None] = mapped_column(Text)

    resolution_action: Mapped[str | None] = mapped_column(Text)

    resolution_outcome: Mapped[str | None] = mapped_column(Text)

    fault_confirmed: Mapped[bool | None] = mapped_column(Boolean)

    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )
