import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Agent(Base):

    __tablename__ = "agents"

    __table_args__ = (
        Index(
            "uq_agents_active_asset",
            "asset_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL")
        ),
        Index(
            "uq_agents_active_device",
            "device_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL")
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )

    device_id: Mapped[uuid.UUID] = mapped_column()

    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"),
        index=True
    )

    hostname: Mapped[str] = mapped_column(String(150))

    operating_system: Mapped[str] = mapped_column(String(100))

    os_version: Mapped[str] = mapped_column(String(500))

    architecture: Mapped[str] = mapped_column(String(50))

    agent_version: Mapped[str | None] = mapped_column(
        String(50)
    )

    token_hash: Mapped[str] = mapped_column(
        String(255),
        unique=True
    )

    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
