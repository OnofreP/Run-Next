from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Coordenadas que forman el recorrido.
class RoutePoint(Base):
    __tablename__ = "route_points"

    __table_args__ = (
        UniqueConstraint(
            "route_id",
            "sequence",
            name="uq_route_points_sequence",
        ),
        CheckConstraint(
            "sequence >= 0",
            name="ck_route_points_sequence",
        ),
        CheckConstraint(
            "latitude BETWEEN -90 AND 90",
            name="ck_route_points_latitude",
        ),
        CheckConstraint(
            "longitude BETWEEN -180 AND 180",
            name="ck_route_points_longitude",
        ),
        CheckConstraint(
            "accuracy_m IS NULL OR "
            "(accuracy_m > 0 AND accuracy_m < 'Infinity'::float8)",
            name="ck_route_points_accuracy",
        ),
        CheckConstraint(
            "speed_mps IS NULL OR "
            "(speed_mps >= 0 AND speed_mps < 'Infinity'::float8)",
            name="ck_route_points_speed",
        ),
        CheckConstraint(
            "altitude_m IS NULL OR "
            "(altitude_m > '-Infinity'::float8 AND "
            "altitude_m < 'Infinity'::float8)",
            name="ck_route_points_altitude",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    route_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("routes.id", ondelete="RESTRICT"),
        nullable=False,
    )

    sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    longitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    altitude_m: Mapped[float | None] = mapped_column(Float)

    accuracy_m: Mapped[float | None] = mapped_column(Float)

    speed_mps: Mapped[float | None] = mapped_column(Float)

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
