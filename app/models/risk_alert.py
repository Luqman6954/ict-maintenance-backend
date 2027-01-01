import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    String,
    Text,
    func,
    text
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RiskAlert(Base):

    __tablename__ = "risk_alerts"

    __table_args__ = (
        CheckConstraint(
            "risk_level IN ('MEDIUM', 'HIGH')",
            name="ck_risk_alert_level"
        ),

        CheckConstraint(
            """
            status IN (
                'OPEN',
                'ACKNOWLEDGED',
                'DISMISSED',
                'CLEARED'
            )
            """,
            name="ck_risk_alert_status"
        ),

        CheckConstraint(
            """
            (status = 'CLEARED' AND cleared_at IS NOT NULL)
            OR
            (status != 'CLEARED' AND cleared_at IS NULL)
            """,
            name="ck_risk_alert_clearance"
        ),

        Index(
            "uq_risk_alert_active_episode",
            "asset_id",
            "reason_code",
            unique=True,
            postgresql_where=text("cleared_at IS NULL")
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"),
        index=True
    )

    opened_assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("risk_assessments.id", ondelete="RESTRICT")
    )

    latest_assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("risk_assessments.id", ondelete="RESTRICT")
    )

    reason_code: Mapped[str] = mapped_column(String(100))

    risk_level: Mapped[str] = mapped_column(String(20))

    title: Mapped[str] = mapped_column(String(200))

    explanation: Mapped[str] = mapped_column(Text)

    recommendation: Mapped[str] = mapped_column(Text)

    evidence: Mapped[dict] = mapped_column(
        JSONB,
        default=dict
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="OPEN",
        index=True
    )

    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    last_detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    dismissed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    dismissed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    dismissal_reason: Mapped[str | None] = mapped_column(Text)

    cleared_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
