from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Rangos de dorsales correspondientes a una categoria.
class CategoryRange(Base):
    __tablename__ = "category_ranges"

    __table_args__ = (
        ForeignKeyConstraint(
            ["race_id", "category_id"],
            ["categories.race_id", "categories.id"],
            name="fk_category_ranges_race_category",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "bib_from >= 1 AND bib_from <= 999999999",
            name="ck_category_ranges_bib_from",
        ),
        CheckConstraint(
            "bib_to >= bib_from AND bib_to <= 999999999",
            name="ck_category_ranges_bib_to",
        ),
        ExcludeConstraint(
            ("race_id", "="),
            (
                text("int4range(bib_from, bib_to, '[]')"),
                "&&",
            ),
            name="ex_category_ranges_no_overlap",
            using="gist",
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

    category_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True,
    )

    bib_from: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bib_to: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
