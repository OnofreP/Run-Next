from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Categorias disponibles dentro de cada carrera.
class Category(Base):
    __tablename__ = "categories"

    __table_args__ = (
        UniqueConstraint(
            "race_id",
            "id",
            name="uq_categories_race_id",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_categories_name",
        ),
        Index(
            "uq_categories_race_name",
            "race_id",
            text("lower(TRIM(BOTH FROM name))"),
            unique=True,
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
            name="fk_categories_race_id_races",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
