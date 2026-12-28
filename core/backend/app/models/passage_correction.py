from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Historial de correcciones sobre registros de paso.
class PassageCorrection(Base):
    __tablename__ = "passage_corrections"

    __table_args__ = (
        ForeignKeyConstraint(
            ["race_id", "passage_id"],
            ["passage_events.race_id", "passage_events.id"],
            name="fk_corrections_race_passage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["race_id", "corrected_runner_id"],
            ["runners.race_id", "runners.id"],
            name="fk_corrections_race_runner",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "action IN ("
            "'change_runner', "
            "'change_time', "
            "'invalidate', "
            "'restore')",
            name="ck_corrections_action",
        ),
        CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_corrections_reason",
        ),
        CheckConstraint(
            "length(trim(operator_name)) > 0",
            name="ck_corrections_operator",
        ),
        CheckConstraint(
            "(action = 'change_runner' "
            "AND corrected_runner_id IS NOT NULL "
            "AND corrected_at IS NULL) "
            "OR "
            "(action = 'change_time' "
            "AND corrected_at IS NOT NULL "
            "AND corrected_runner_id IS NULL) "
            "OR "
            "(action IN ('invalidate', 'restore') "
            "AND corrected_runner_id IS NULL "
            "AND corrected_at IS NULL)",
            name="ck_corrections_payload",
        ),
        Index(
            "ix_corrections_passage_created",
            "passage_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    race_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    passage_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    corrected_runner_id: Mapped[UUID | None] = mapped_column(
        Uuid,
    )

    corrected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    operator_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
