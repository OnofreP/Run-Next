from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.schemas.event import (
    EventCreate,
    EventUpdate,
    EventResponse,
    EventListResponse,
    EventStatus,
)

from app.services.event_service import (
    EventService,
    EventNotFoundError,
    EventStateError,
)


router = APIRouter(
    prefix="/events",
    tags=["Eventos"],
)

Database = Annotated[
    Session,
    Depends(get_db),
]


@router.post(
    "",
    response_model=EventResponse,
    status_code=201,
)
def create_event(
    data: EventCreate,
    db: Database,
):
    try:
        event = EventService.create(
            db,
            data,
        )

        response = EventResponse.model_validate(
            event
        )

        db.commit()

        return response

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="No fue posible crear el evento",
        )


@router.get(
    "",
    response_model=EventListResponse,
)
def list_events(
    db: Database,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 50,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    status: EventStatus | None = None,
):
    events, total = EventService.list(
        db,
        limit=limit,
        offset=offset,
        status=status,
    )

    return EventListResponse(
        items=[
            EventResponse.model_validate(event)
            for event in events
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{event_id}",
    response_model=EventResponse,
)
def get_event(
    event_id: UUID,
    db: Database,
):
    try:
        return EventService.get(
            db,
            event_id,
        )

    except EventNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )


@router.patch(
    "/{event_id}",
    response_model=EventResponse,
)
def update_event(
    event_id: UUID,
    data: EventUpdate,
    db: Database,
):
    try:
        event = EventService.update(
            db,
            event_id,
            data,
        )

        response = EventResponse.model_validate(
            event
        )

        db.commit()

        return response

    except EventNotFoundError as error:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except EventStateError as error:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error),
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="No fue posible actualizar el evento",
        )
