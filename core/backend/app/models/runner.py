from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Corredores identificados por su dorsal.
class Runner(Base):
    __tablename__ = "runners"

    __table_args__ = (
        UniqueConstraint(
            "race_id",
            "id",
            "bib",
            name="uq_runners_capture_identity",
        ),
        UniqueConstraint(
            "race_id",
            "bib",
            name="uq_runners_race_bib",
        ),
        UniqueConstraint(
            "race_id",
            "id",
            name="uq_runners_race_id",
        ),
        ForeignKeyConstraint(
            ["race_id", "category_id"],
            ["categories.race_id", "categories.id"],
            name="fk_runners_race_category",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "bib >= 1 AND bib <= 999999999",
            name="ck_runners_bib",
        ),
        CheckConstraint(
            "source IN ('manual', 'automatic', 'import')",
            name="ck_runners_source",
        ),
        CheckConstraint(
            "name IS NULL OR length(trim(name)) > 0",
            name="ck_runners_name",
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
            name="fk_runners_race_id_races",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    category_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        nullable=True,
        index=True,
    )

    bib: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'automatic'"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
