from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Puntos de control de una carrera.
class Checkpoint(Base):
    __tablename__ = "checkpoints"

    __table_args__ = (
        UniqueConstraint(
            "race_id",
            "id",
            name="uq_checkpoints_race_id",
        ),
        UniqueConstraint(
            "race_id",
            "position",
            name="uq_checkpoints_race_position",
        ),
        UniqueConstraint(
            "race_id",
            "name",
            name="uq_checkpoints_race_name",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_checkpoints_name",
        ),
        CheckConstraint(
            "position >= 0",
            name="ck_checkpoints_position",
        ),
        CheckConstraint(
            "type IN ('start', 'intermediate', 'finish')",
            name="ck_checkpoints_type",
        ),
        CheckConstraint(
            "capture_mode IN ('manual', 'camera', 'hybrid')",
            name="ck_checkpoints_capture_mode",
        ),
        CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="ck_checkpoints_latitude",
        ),
        CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="ck_checkpoints_longitude",
        ),
        CheckConstraint(
            "(latitude IS NULL) = (longitude IS NULL)",
            name="ck_checkpoints_coordinates",
        ),
        CheckConstraint(
            "distance_m IS NULL OR "
            "(distance_m >= 0 AND distance_m < 'Infinity'::float8)",
            name="ck_checkpoints_distance",
        ),
        CheckConstraint(
            "type != 'start' OR position = 0",
            name="ck_checkpoints_start_position",
        ),
        CheckConstraint(
            "type = 'start' OR position > 0",
            name="ck_checkpoints_other_position",
        ),
        CheckConstraint(
            "type != 'start' OR distance_m = 0",
            name="ck_checkpoints_start_distance",
        ),
        CheckConstraint(
            "type = 'intermediate' OR required",
            name="ck_checkpoints_required_endpoints",
        ),
        Index(
            "uq_checkpoints_single_start",
            "race_id",
            unique=True,
            postgresql_where=text("type = 'start'"),
        ),
        Index(
            "uq_checkpoints_single_finish",
            "race_id",
            unique=True,
            postgresql_where=text("type = 'finish'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    race_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "races.id",
            name="fk_checkpoints_race_id_races",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    latitude: Mapped[float | None] = mapped_column(Float)

    longitude: Mapped[float | None] = mapped_column(Float)

    distance_m: Mapped[float | None] = mapped_column(Float)

    capture_mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'manual'"),
    )

    required: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )

    active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
