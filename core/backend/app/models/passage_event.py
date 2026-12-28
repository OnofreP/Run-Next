from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKeyConstraint,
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


# Registro original del paso de un corredor.
class PassageEvent(Base):
    __tablename__ = "passage_events"

    __table_args__ = (
        UniqueConstraint(
            "device_id",
            "id",
            name="uq_passages_device_id",
        ),
        CheckConstraint(
            "(monotonic_ms IS NULL) = "
            "(clock_session_id IS NULL)",
            name="ck_passages_clock_session",
        ),
        ForeignKeyConstraint(
            ["race_id", "runner_id", "bib"],
            ["runners.race_id", "runners.id", "runners.bib"],
            name="fk_passages_race_runner",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            [
                "assignment_id",
                "race_id",
                "checkpoint_id",
                "device_id",
            ],
            [
                "device_assignments.id",
                "device_assignments.race_id",
                "device_assignments.checkpoint_id",
                "device_assignments.device_id",
            ],
            name="fk_passages_capture_context",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "race_id",
            "id",
            name="uq_passages_race_id",
        ),
        CheckConstraint(
            "bib >= 1 AND bib <= 999999999",
            name="ck_passages_bib",
        ),
        CheckConstraint(
            "source IN ('manual', 'camera')",
            name="ck_passages_source",
        ),
        CheckConstraint(
            "confidence IS NULL OR confidence BETWEEN 0 AND 1",
            name="ck_passages_confidence",
        ),
        CheckConstraint(
            "monotonic_ms IS NULL OR monotonic_ms >= 0",
            name="ck_passages_monotonic",
        ),
        CheckConstraint(
            "clock_uncertainty_ms IS NULL "
            "OR clock_uncertainty_ms >= 0",
            name="ck_passages_clock_uncertainty",
        ),
        Index(
            "ix_passages_race_checkpoint_time",
            "race_id",
            "checkpoint_id",
            "captured_at",
        ),
        Index(
            "ix_passages_runner_time",
            "runner_id",
            "captured_at",
        ),
    )

    # UUID generado desde el dispositivo de origen.
    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
    )

    race_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    runner_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    checkpoint_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    device_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    assignment_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    bib: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Fecha original registrada por el dispositivo.
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Tiempo monotono del dispositivo, si esta disponible.
    monotonic_ms: Mapped[int | None] = mapped_column(
        BigInteger,
    )

    # Identificador de la sesion del reloj monotono.
    clock_session_id: Mapped[UUID | None] = mapped_column(
        Uuid,
    )

    # Desfase estimado respecto al reloj de referencia.
    clock_offset_ms: Mapped[int | None] = mapped_column(
        BigInteger,
    )

    clock_uncertainty_ms: Mapped[int | None] = mapped_column(
        BigInteger,
    )

    # Confianza del reconocimiento automatico.
    confidence: Mapped[float | None] = mapped_column(
        Float,
    )

    # Fecha de recepcion en el nucleo central.
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
