from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Event, Race, Route, RoutePoint


def create_route(db, **changes):
    now = datetime.now(timezone.utc)

    values = {
        "name": "Recorrido de pruebas",
        "distance_m": 973.0,
        "duration_ms": 252443,
        "started_at": now,
        "finished_at": now + timedelta(milliseconds=252443),
    }

    values.update(changes)

    route = Route(**values)

    db.add(route)
    db.flush()

    return route


def create_point(db, route, sequence=0, **changes):
    values = {
        "route_id": route.id,
        "sequence": sequence,
        "latitude": 18.96,
        "longitude": -99.64,
        "altitude_m": 1709.9,
        "accuracy_m": 10.4,
        "speed_mps": 3.8,
        "recorded_at": route.started_at,
    }

    values.update(changes)

    point = RoutePoint(**values)

    db.add(point)
    db.flush()

    return point


def test_create_route(db):
    route = create_route(db)

    assert route.id is not None
    assert route.source == "mobile"
    assert route.distance_m == 973.0


def test_preserve_mobile_uuid(db):
    mobile_id = uuid4()

    route = create_route(db, id=mobile_id)

    assert route.id == mobile_id


def test_create_route_point(db):
    route = create_route(db)
    point = create_point(db, route)

    assert point.route_id == route.id
    assert point.sequence == 0
    assert point.accuracy_m == 10.4


def test_ordered_points(db):
    route = create_route(db)

    create_point(db, route, sequence=2)
    create_point(db, route, sequence=0)
    create_point(db, route, sequence=1)

    points = db.scalars(
        select(RoutePoint)
        .where(RoutePoint.route_id == route.id)
        .order_by(RoutePoint.sequence)
    ).all()

    assert [point.sequence for point in points] == [0, 1, 2]


def test_duplicate_sequence(db):
    route = create_route(db)

    create_point(db, route)

    with pytest.raises(IntegrityError):
        create_point(db, route)


@pytest.mark.parametrize(
    "changes",
    [
        {"latitude": 91},
        {"longitude": -181},
        {"accuracy_m": -1},
        {"speed_mps": -5},
        {"sequence": -1},
        {"latitude": float("nan")},
        {"altitude_m": float("inf")},
    ],
)
def test_invalid_point(db, changes):
    route = create_route(db)

    with pytest.raises(IntegrityError):
        create_point(db, route, **changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"distance_m": -100},
        {"duration_ms": -1},
        {"distance_m": float("nan")},
        {"source": "incorrecto"},
    ],
)
def test_invalid_route(db, changes):
    with pytest.raises(IntegrityError):
        create_route(db, **changes)


def test_assign_route_to_race(db):
    route = create_route(db)

    event = Event(name="Evento de pruebas")

    db.add(event)
    db.flush()

    race = Race(
        event_id=event.id,
        route_id=route.id,
        name="5K",
        distance_m=5000,
    )

    db.add(race)
    db.flush()

    assert race.route_id == route.id


def test_prevent_route_deletion(db):
    route = create_route(db)

    create_point(db, route)

    db.delete(route)

    with pytest.raises(IntegrityError):
        db.flush()
