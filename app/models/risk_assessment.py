import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    String,
    func
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RiskAssessment(Base):

    __tablename__ = "risk_assessments"

    __table_args__ = (
        CheckConstraint(
            "risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'UNKNOWN')",
            name="ck_risk_assessments_level"
        ),

        Index(
            "ix_risk_assessments_asset_time",
            "asset_id",
            "assessed_at"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT")
    )

    risk_level: Mapped[str] = mapped_column(String(20))

    method: Mapped[str] = mapped_column(String(50))

    method_version: Mapped[str] = mapped_column(String(50))

    reasons: Mapped[list] = mapped_column(
        JSONB,
        default=list
    )

    coverage: Mapped[dict] = mapped_column(
        JSONB,
        default=dict
    )

    observation_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    observation_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
