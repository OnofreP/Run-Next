from uuid import uuid4

import pytest

from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Event, Race


@pytest.fixture
def db():
    settings = get_settings()
    engine = create_engine(settings.test_database_url)

    try:
        with engine.connect() as connection:
            row = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()

            # Nunca realizamos escrituras en la base principal.
            if row[0] != "run_next_test_db":
                raise RuntimeError("Base de pruebas incorrecta")

            if row[1] != "run_next_test_user":
                raise RuntimeError("Usuario de pruebas incorrecto")

            connection.rollback()

            session = Session(bind=connection)

            try:
                yield session
            finally:
                session.rollback()
                session.close()

    finally:
        engine.dispose()


def create_event(db):
    event = Event(
        name="Evento de pruebas",
        location="Villa Guerrero",
    )

    db.add(event)
    db.flush()

    return event


def test_create_event(db):
    event = create_event(db)

    assert event.id is not None
    assert event.status == "draft"
    assert event.created_at is not None


def test_multiple_races(db):
    event = create_event(db)

    race_5k = Race(
        event_id=event.id,
        name="5K",
        distance_m=5000,
    )

    race_10k = Race(
        event_id=event.id,
        name="10K",
        distance_m=10000,
    )

    db.add_all([race_5k, race_10k])
    db.flush()

    assert race_5k.id != race_10k.id
    assert race_5k.event_id == race_10k.event_id
    assert race_5k.status == "pending"


def test_invalid_distance(db):
    event = create_event(db)

    race = Race(
        event_id=event.id,
        name="Distancia incorrecta",
        distance_m=-5000,
    )

    db.add(race)

    with pytest.raises(IntegrityError):
        db.flush()


def test_invalid_event_status(db):
    event = Event(
        name="Evento incorrecto",
        status="incorrecto",
    )

    db.add(event)

    with pytest.raises(IntegrityError):
        db.flush()


def test_race_without_event(db):
    race = Race(
        event_id=uuid4(),
        name="5K",
        distance_m=5000,
    )

    db.add(race)

    with pytest.raises(IntegrityError):
        db.flush()


def test_duplicate_race(db):
    event = create_event(db)

    db.add_all([
        Race(
            event_id=event.id,
            name="5K",
            distance_m=5000,
        ),
        Race(
            event_id=event.id,
            name="5K",
            distance_m=5000,
        ),
    ])

    with pytest.raises(IntegrityError):
        db.flush()


def test_active_race_without_start(db):
    event = create_event(db)

    race = Race(
        event_id=event.id,
        name="5K",
        distance_m=5000,
        status="active",
    )

    db.add(race)

    with pytest.raises(IntegrityError):
        db.flush()


def test_finished_race_without_times(db):
    event = create_event(db)

    race = Race(
        event_id=event.id,
        name="5K",
        distance_m=5000,
        status="finished",
    )

    db.add(race)

    with pytest.raises(IntegrityError):
        db.flush()
