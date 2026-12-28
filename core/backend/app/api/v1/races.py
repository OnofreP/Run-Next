from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.schemas.race import (
    RaceCreate,
    RaceUpdate,
    RaceResponse,
    RaceListResponse,
    RaceStatus,
)

from app.services.event_service import (
    EventNotFoundError,
)

from app.services.race_service import (
    RaceService,
    RaceNotFoundError,
    RaceStateError,
    RaceConflictError,
    RouteNotFoundError,
)


router = APIRouter(
    tags=["Carreras"],
)

Database = Annotated[
    Session,
    Depends(get_db),
]


# Convertimos los errores del servicio
# en respuestas HTTP controladas.
def handle_error(db: Session, error: Exception):
    db.rollback()

    if isinstance(
        error,
        (
            EventNotFoundError,
            RaceNotFoundError,
            RouteNotFoundError,
        ),
    ):
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    if isinstance(
        error,
        (RaceStateError, RaceConflictError),
    ):
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    if isinstance(error, IntegrityError):
        raise HTTPException(
            status_code=409,
            detail="Conflicto de integridad de la carrera",
        ) from error

    raise HTTPException(
        status_code=500,
        detail="No fue posible completar la operacion",
    ) from error


EXPECTED_ERRORS = (
    EventNotFoundError,
    RaceNotFoundError,
    RouteNotFoundError,
    RaceStateError,
    RaceConflictError,
    SQLAlchemyError,
)


@router.post(
    "/events/{event_id}/races",
    response_model=RaceResponse,
    status_code=201,
)
def create_race(
    event_id: UUID,
    data: RaceCreate,
    db: Database,
):
    try:
        race = RaceService.create(
            db,
            event_id,
            data,
        )

        response = RaceResponse.model_validate(
            race
        )

        db.commit()

        return response

    except EXPECTED_ERRORS as error:
        handle_error(db, error)


@router.get(
    "/events/{event_id}/races",
    response_model=RaceListResponse,
)
def list_races(
    event_id: UUID,
    db: Database,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 50,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    status: RaceStatus | None = None,
):
    try:
        races, total = RaceService.list(
            db,
            event_id,
            limit=limit,
            offset=offset,
            status=status,
        )

        return RaceListResponse(
            items=[
                RaceResponse.model_validate(race)
                for race in races
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    except EXPECTED_ERRORS as error:
        handle_error(db, error)


@router.get(
    "/races/{race_id}",
    response_model=RaceResponse,
)
def get_race(
    race_id: UUID,
    db: Database,
):
    try:
        return RaceService.get(
            db,
            race_id,
        )

    except EXPECTED_ERRORS as error:
        handle_error(db, error)


@router.patch(
    "/races/{race_id}",
    response_model=RaceResponse,
)
def update_race(
    race_id: UUID,
    data: RaceUpdate,
    db: Database,
):
    try:
        race = RaceService.update(
            db,
            race_id,
            data,
        )

        response = RaceResponse.model_validate(
            race
        )

        db.commit()

        return response

    except EXPECTED_ERRORS as error:
        handle_error(db, error)
