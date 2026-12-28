from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Carrera individual dentro de un evento deportivo.
class Race(Base):
    __tablename__ = "races"

    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "name",
            name="uq_races_event_name",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_races_name",
        ),
        CheckConstraint(
            "distance_m > 0",
            name="ck_races_distance",
        ),
        CheckConstraint(
            "status IN ('pending', 'active', "
            "'finished', 'cancelled')",
            name="ck_races_status",
        ),
        CheckConstraint(
            "finished_at IS NULL OR "
            "(started_at IS NOT NULL AND "
            "finished_at >= started_at)",
            name="ck_races_time_order",
        ),
        CheckConstraint(
            "status != 'active' OR "
            "(started_at IS NOT NULL AND finished_at IS NULL)",
            name="ck_races_active_time",
        ),
        CheckConstraint(
            "status != 'finished' OR finished_at IS NOT NULL",
            name="ck_races_finished_time",
        ),
        CheckConstraint(
            "status != 'pending' OR "
            "(started_at IS NULL AND finished_at IS NULL)",
            name="ck_races_pending_time",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    event_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    route_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("routes.id", name="fk_races_route_id_routes", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    distance_m: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'pending'"),
    )

    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
