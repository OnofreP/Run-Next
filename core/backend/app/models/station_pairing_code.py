from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint, DateTime, ForeignKeyConstraint, String, Uuid, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StationPairingCode(Base):
    """Invitación temporal a un checkpoint; conserva historial de consumo."""

    __tablename__ = "station_pairing_codes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["race_id", "checkpoint_id"],
            ["checkpoints.race_id", "checkpoints.id"],
            name="fk_station_pairing_checkpoint",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assignment_id", "race_id", "checkpoint_id", "device_id"],
            ["device_assignments.id", "device_assignments.race_id",
             "device_assignments.checkpoint_id", "device_assignments.device_id"],
            name="fk_station_pairing_assignment",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "code_hash ~ '^[0-9a-f]{64}$'",
            name="ck_station_pairing_hash",
        ),
        CheckConstraint(
            "capture_mode IN ('manual', 'camera', 'hybrid')",
            name="ck_station_pairing_mode",
        ),
        CheckConstraint("expires_at > issued_at", name="ck_station_pairing_expiry"),
        CheckConstraint(
            "(used_at IS NULL AND device_id IS NULL AND assignment_id IS NULL) OR "
            "(used_at IS NOT NULL AND device_id IS NOT NULL AND assignment_id IS NOT NULL)",
            name="ck_station_pairing_used",
        ),
        CheckConstraint(
            "used_at IS NULL OR (used_at >= issued_at AND used_at < expires_at)",
            name="ck_station_pairing_used_at",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR (used_at IS NULL AND revoked_at >= issued_at)",
            name="ck_station_pairing_revoked_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    race_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    checkpoint_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    capture_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    device_id: Mapped[UUID | None] = mapped_column(Uuid)
    assignment_id: Mapped[UUID | None] = mapped_column(Uuid, unique=True)
