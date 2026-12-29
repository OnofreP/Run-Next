from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StationInstallation(Base):
    """Identidad persistente por instalación; nunca guarda la clave en claro."""

    __tablename__ = "station_installations"
    __table_args__ = (
        CheckConstraint(
            "secret_hash ~ '^[0-9a-f]{64}$'",
            name="ck_station_installations_hash",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_station_installations_revoked_at",
        ),
    )

    installation_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    device_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("devices.id", name="fk_station_installations_device", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    secret_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
