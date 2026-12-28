from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Asignacion de dispositivos a puntos de control.
class DeviceAssignment(Base):
    __tablename__ = "device_assignments"

    __table_args__ = (
        ForeignKeyConstraint(
            ["race_id", "checkpoint_id"],
            ["checkpoints.race_id", "checkpoints.id"],
            name="fk_assignments_race_checkpoint",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "id",
            "race_id",
            "checkpoint_id",
            "device_id",
            name="uq_assignments_capture_context",
        ),
        CheckConstraint(
            "capture_mode IN ('manual', 'camera', 'hybrid')",
            name="ck_assignments_capture_mode",
        ),
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= assigned_at",
            name="ck_assignments_time_order",
        ),
        Index(
            "uq_assignments_active_device",
            "device_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    device_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "devices.id",
            name="fk_assignments_device_id_devices",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    race_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True,
    )

    checkpoint_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True,
    )

    capture_mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'manual'"),
    )

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )
