from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    Integer,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Recorridos registrados desde los dispositivos.
class Route(Base):
    __tablename__ = "routes"

    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_routes_name",
        ),
        CheckConstraint(
            "distance_m >= 0 AND distance_m < 'Infinity'::float8",
            name="ck_routes_distance",
        ),
        CheckConstraint(
            "duration_ms >= 0",
            name="ck_routes_duration",
        ),
        CheckConstraint(
            "point_count >= 0",
            name="ck_routes_point_count",
        ),
        CheckConstraint(
            "finished_at >= started_at",
            name="ck_routes_time_order",
        ),
        CheckConstraint(
            "source IN ('mobile', 'gpx', 'manual')",
            name="ck_routes_source",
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

    distance_m: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    duration_ms: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    point_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'mobile'"),
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    finished_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
