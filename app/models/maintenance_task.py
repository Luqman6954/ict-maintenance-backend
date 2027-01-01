import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MaintenanceTask(Base):

    __tablename__ = "maintenance_tasks"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_tasks_status"
        ),

        CheckConstraint(
            "priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_tasks_priority"
        ),

        CheckConstraint(
            """
            (
                status = 'COMPLETED'
                AND completed_at IS NOT NULL
                AND completed_by IS NOT NULL
                AND diagnosed_fault IS NOT NULL
                AND actions_taken IS NOT NULL
                AND confirmed_outcome IS NOT NULL
                AND fault_confirmed IS NOT NULL
            )
            OR
            (
                status != 'COMPLETED'
                AND completed_at IS NULL
                AND completed_by IS NULL
                AND diagnosed_fault IS NULL
                AND actions_taken IS NULL
                AND confirmed_outcome IS NULL
                AND fault_confirmed IS NULL
            )
            """,
            name="ck_tasks_completion"
        ),

        CheckConstraint(
            """
            (
                status = 'CANCELLED'
                AND cancellation_reason IS NOT NULL
                AND cancelled_by IS NOT NULL
                AND cancelled_at IS NOT NULL
            )
            OR
            (
                status != 'CANCELLED'
                AND cancellation_reason IS NULL
                AND cancelled_by IS NULL
                AND cancelled_at IS NULL
            )
            """,
            name="ck_tasks_cancellation"
        ),

        Index(
            "ix_tasks_asset_status",
            "asset_id",
            "status"
        ),

        Index(
            "ix_tasks_assignee_status",
            "assigned_to",
            "status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT")
    )

    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        index=True
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    assigned_to: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    alert_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("risk_alerts.id", name="fk_maintenance_tasks_alert_id", ondelete="RESTRICT"),
        index=True
    )

    title: Mapped[str] = mapped_column(String(200))

    description: Mapped[str] = mapped_column(Text)

    priority: Mapped[str] = mapped_column(String(20))

    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        index=True
    )

    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    diagnosed_fault: Mapped[str | None] = mapped_column(Text)

    actions_taken: Mapped[str | None] = mapped_column(Text)

    confirmed_outcome: Mapped[str | None] = mapped_column(Text)

    fault_confirmed: Mapped[bool | None] = mapped_column(Boolean)

    completed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    cancellation_reason: Mapped[str | None] = mapped_column(Text)

    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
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
