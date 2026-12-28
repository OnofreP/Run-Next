from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Race, Route

from app.schemas.race import (
    RaceCreate,
    RaceUpdate,
)

from app.services.event_service import (
    EventService,
)


class RaceNotFoundError(Exception):
    pass


class RaceStateError(Exception):
    pass


class RaceConflictError(Exception):
    pass


class RouteNotFoundError(Exception):
    pass


class RaceService:

    @staticmethod
    def validate_route(
        db: Session,
        route_id: UUID | None,
    ):
        if route_id is None:
            return

        if db.get(Route, route_id) is None:
            raise RouteNotFoundError(
                "Recorrido no encontrado"
            )

    @staticmethod
    def validate_name(
        db: Session,
        event_id: UUID,
        name: str,
        exclude_id: UUID | None = None,
    ):
        statement = select(Race.id).where(
            Race.event_id == event_id,
            func.lower(func.trim(Race.name))
            == name.strip().lower(),
        )

        if exclude_id is not None:
            statement = statement.where(
                Race.id != exclude_id
            )

        if db.scalars(statement).first() is not None:
            raise RaceConflictError(
                "Ya existe una carrera con ese nombre"
            )

    @staticmethod
    def create(
        db: Session,
        event_id: UUID,
        data: RaceCreate,
    ) -> Race:

        # Bloqueamos el evento para serializar
        # los cambios de configuracion.
        event = EventService.get(
            db,
            event_id,
            lock=True,
        )

        if event.status not in (
            "draft",
            "scheduled",
        ):
            raise RaceStateError(
                "El evento no permite agregar carreras"
            )

        RaceService.validate_route(
            db,
            data.route_id,
        )

        RaceService.validate_name(
            db,
            event_id,
            data.name,
        )

        race = Race(
            event_id=event_id,
            status="pending",
            **data.model_dump(),
        )

        db.add(race)
        db.flush()
        db.refresh(race)

        return race

    @staticmethod
    def get(
        db: Session,
        race_id: UUID,
        lock: bool = False,
    ) -> Race:

        statement = select(Race).where(
            Race.id == race_id
        )

        if lock:
            statement = statement.with_for_update()

        race = db.scalar(statement)

        if race is None:
            raise RaceNotFoundError(
                "Carrera no encontrada"
            )

        return race

    @staticmethod
    def list(
        db: Session,
        event_id: UUID,
        limit: int = 50,
        offset: int = 0,
        status: str | None = None,
    ):
        EventService.get(db, event_id)

        statement = select(Race).where(
            Race.event_id == event_id
        )

        count_statement = (
            select(func.count())
            .select_from(Race)
            .where(Race.event_id == event_id)
        )

        if status is not None:
            statement = statement.where(
                Race.status == status
            )

            count_statement = count_statement.where(
                Race.status == status
            )

        total = db.scalar(count_statement) or 0

        races = db.scalars(
            statement
            .order_by(
                Race.created_at.desc(),
                Race.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        ).all()

        return races, total

    @staticmethod
    def update(
        db: Session,
        race_id: UUID,
        data: RaceUpdate,
    ) -> Race:

        current = RaceService.get(
            db,
            race_id,
        )

        # Conservamos el orden de bloqueos:
        # primero evento y despues carrera.
        event = EventService.get(
            db,
            current.event_id,
            lock=True,
        )

        race = RaceService.get(
            db,
            race_id,
            lock=True,
        )

        db.refresh(race)

        if event.status not in (
            "draft",
            "scheduled",
        ):
            raise RaceStateError(
                "El evento no permite modificaciones"
            )

        if race.status != "pending":
            raise RaceStateError(
                "La carrera ya no permite modificaciones"
            )

        changes = data.model_dump(
            exclude_unset=True
        )

        if "route_id" in changes:
            RaceService.validate_route(
                db,
                changes["route_id"],
            )

        if "name" in changes:
            RaceService.validate_name(
                db,
                race.event_id,
                changes["name"],
                exclude_id=race.id,
            )

        for field, value in changes.items():
            setattr(race, field, value)

        db.flush()
        db.refresh(race)

        return race
