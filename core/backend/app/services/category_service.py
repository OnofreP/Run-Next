import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CategoryRange


class CategoryService:

    @staticmethod
    def parse_bib(value: str | int) -> int:
        # Validamos y normalizamos el dorsal.
        if isinstance(value, bool):
            raise ValueError("Dorsal invalido")

        if not isinstance(value, (str, int)):
            raise ValueError("Dorsal invalido")

        raw = str(value).strip()

        if not re.fullmatch(r"[0-9]+", raw):
            raise ValueError("Dorsal invalido")

        normalized = raw.lstrip("0")

        if not normalized or len(normalized) > 9:
            raise ValueError("Dorsal fuera de rango")

        bib = int(normalized)

        if not 1 <= bib <= 999999999:
            raise ValueError("Dorsal fuera de rango")

        return bib

    @staticmethod
    def resolve_category(
        db: Session,
        race_id: UUID,
        bib: str | int,
    ) -> UUID | None:

        number = CategoryService.parse_bib(bib)

        query = select(CategoryRange.category_id).where(
            CategoryRange.race_id == race_id,
            CategoryRange.bib_from <= number,
            CategoryRange.bib_to >= number,
        )

        return db.execute(query).scalar_one_or_none()
