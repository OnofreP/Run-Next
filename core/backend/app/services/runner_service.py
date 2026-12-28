from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Race, Runner
from app.services.category_service import CategoryService


class RunnerService:

    @staticmethod
    def get_or_create(
        db: Session,
        race_id: UUID,
        bib: str | int,
    ) -> Runner:

        number = CategoryService.parse_bib(bib)

        # Bloqueamos la carrera durante la operacion.
        race = db.execute(
            select(Race)
            .where(Race.id == race_id)
            .with_for_update()
        ).scalar_one_or_none()

        if race is None:
            raise ValueError("La carrera no existe")

        if race.status not in ("active", "finished"):
            raise ValueError(
                "La carrera no admite registros automaticos"
            )

        query = select(Runner).where(
            Runner.race_id == race_id,
            Runner.bib == number,
        )

        existing = db.execute(query).scalar_one_or_none()

        # Conservamos la informacion del corredor existente.
        if existing is not None:
            return existing

        category_id = CategoryService.resolve_category(
            db,
            race_id,
            number,
        )

        statement = insert(Runner).values(
            id=uuid4(),
            race_id=race_id,
            category_id=category_id,
            bib=number,
            source="automatic",
        ).on_conflict_do_nothing(
            constraint="uq_runners_race_bib"
        )

        db.execute(statement)

        runner = db.execute(query).scalar_one()

        return runner
