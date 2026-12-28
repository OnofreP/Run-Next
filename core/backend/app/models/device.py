from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Dispositivos registrados dentro de Run Next.
class Device(Base):
    __tablename__ = "devices"

    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_devices_name",
        ),
        CheckConstraint(
            "type IN ('core', 'mobile', 'tablet', 'station')",
            name="ck_devices_type",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    platform: Mapped[str | None] = mapped_column(
        String(50),
    )

    app_version: Mapped[str | None] = mapped_column(
        String(30),
    )

    active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )

    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
