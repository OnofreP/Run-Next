from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Event

from app.schemas.event import (
    EventCreate,
    EventUpdate,
)


class EventNotFoundError(Exception):
    pass


class EventStateError(Exception):
    pass


class EventService:

    @staticmethod
    def create(
        db: Session,
        data: EventCreate,
    ) -> Event:

        event = Event(
            **data.model_dump(),
            status="draft",
        )

        db.add(event)
        db.flush()
        db.refresh(event)

        return event

    @staticmethod
    def get(
        db: Session,
        event_id: UUID,
        lock: bool = False,
    ) -> Event:

        statement = select(Event).where(
            Event.id == event_id
        )

        if lock:
            statement = statement.with_for_update()

        event = db.scalar(statement)

        if event is None:
            raise EventNotFoundError(
                "Evento no encontrado"
            )

        return event

    @staticmethod
    def list(
        db: Session,
        limit: int = 50,
        offset: int = 0,
        status: str | None = None,
    ):

        statement = select(Event)

        count_statement = (
            select(func.count())
            .select_from(Event)
        )

        if status is not None:
            statement = statement.where(
                Event.status == status
            )

            count_statement = count_statement.where(
                Event.status == status
            )

        total = db.scalar(count_statement) or 0

        events = db.scalars(
            statement
            .order_by(
                Event.created_at.desc(),
                Event.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        ).all()

        return events, total

    @staticmethod
    def update(
        db: Session,
        event_id: UUID,
        data: EventUpdate,
    ) -> Event:

        event = EventService.get(
            db,
            event_id,
            lock=True,
        )

        if event.status not in (
            "draft",
            "scheduled",
        ):
            raise EventStateError(
                "El estado del evento no permite modificaciones"
            )

        changes = data.model_dump(
            exclude_unset=True
        )

        for field, value in changes.items():
            setattr(event, field, value)

        db.flush()
        db.refresh(event)

        return event
