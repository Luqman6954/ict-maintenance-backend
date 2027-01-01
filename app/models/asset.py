import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Asset(Base):

    __tablename__ = "assets"

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'UNDER_MAINTENANCE', 'RETIRED')",
            name="ck_assets_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )

    asset_tag: Mapped[str] = mapped_column(
        String(100), unique=True
    )

    name: Mapped[str] = mapped_column(String(150))

    manufacturer: Mapped[str | None] = mapped_column(String(100))

    model: Mapped[str | None] = mapped_column(String(100))

    serial_number: Mapped[str | None] = mapped_column(String(100))

    location: Mapped[str] = mapped_column(String(150))

    operating_system: Mapped[str | None] = mapped_column(String(100))

    status: Mapped[str] = mapped_column(
        String(30), default="ACTIVE"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )
