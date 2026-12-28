from uuid import uuid4

import pytest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Event, Race, Checkpoint


def create_race(db):
    event = Event(name="Evento de checkpoints")

    db.add(event)
    db.flush()

    race = Race(
        event_id=event.id,
        name="10K",
        distance_m=10000,
    )

    db.add(race)
    db.flush()

    return race


def create_checkpoint(db, race, **changes):
    values = {
        "race_id": race.id,
        "name": "Checkpoint 1",
        "position": 1,
        "type": "intermediate",
        "distance_m": 2500,
    }

    values.update(changes)

    checkpoint = Checkpoint(**values)

    db.add(checkpoint)
    db.flush()

    return checkpoint


def test_create_checkpoint(db):
    race = create_race(db)
    checkpoint = create_checkpoint(db, race)

    assert checkpoint.id is not None
    assert checkpoint.capture_mode == "manual"
    assert checkpoint.required is True
    assert checkpoint.active is True


def test_complete_checkpoint_sequence(db):
    race = create_race(db)

    create_checkpoint(
        db,
        race,
        name="Salida",
        position=0,
        type="start",
        distance_m=0,
    )

    create_checkpoint(db, race)

    create_checkpoint(
        db,
        race,
        name="Meta",
        position=2,
        type="finish",
        distance_m=10000,
    )

    checkpoints = db.scalars(
        select(Checkpoint)
        .where(Checkpoint.race_id == race.id)
        .order_by(Checkpoint.position)
    ).all()

    assert [c.type for c in checkpoints] == [
        "start",
        "intermediate",
        "finish",
    ]


def test_duplicate_position(db):
    race = create_race(db)

    create_checkpoint(db, race)

    with pytest.raises(IntegrityError):
        create_checkpoint(
            db,
            race,
            name="Otro checkpoint",
        )


def test_duplicate_name(db):
    race = create_race(db)

    create_checkpoint(db, race)

    with pytest.raises(IntegrityError):
        create_checkpoint(db, race, position=2)


def test_duplicate_finish(db):
    race = create_race(db)

    create_checkpoint(
        db,
        race,
        name="Meta",
        position=2,
        type="finish",
    )

    with pytest.raises(IntegrityError):
        create_checkpoint(
            db,
            race,
            name="Segunda meta",
            position=3,
            type="finish",
        )


def test_duplicate_start(db):
    race = create_race(db)

    create_checkpoint(
        db,
        race,
        name="Salida",
        position=0,
        type="start",
        distance_m=0,
    )

    with pytest.raises(IntegrityError):
        create_checkpoint(
            db,
            race,
            name="Segunda salida",
            position=0,
            type="start",
            distance_m=0,
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"latitude": 91, "longitude": 0},
        {"latitude": 0, "longitude": -181},
        {"latitude": 18.96},
        {"longitude": -99.64},
        {"position": -1},
        {"position": 0},
        {"distance_m": -100},
        {"distance_m": float("nan")},
        {"type": "incorrecto"},
        {"capture_mode": "incorrecto"},
        {"race_id": uuid4()},
        {"name": "   "},
        {"type": "finish", "required": False},
        {"type": "start", "position": 0, "distance_m": 10},
    ],
)
def test_invalid_checkpoint(db, changes):
    race = create_race(db)

    with pytest.raises(IntegrityError):
        create_checkpoint(db, race, **changes)


@pytest.mark.parametrize(
    "mode",
    ["manual", "camera", "hybrid"],
)
def test_capture_modes(db, mode):
    race = create_race(db)

    checkpoint = create_checkpoint(
        db,
        race,
        capture_mode=mode,
    )

    assert checkpoint.capture_mode == mode


def test_checkpoint_with_gps(db):
    race = create_race(db)

    checkpoint = create_checkpoint(
        db,
        race,
        latitude=18.96,
        longitude=-99.64,
    )

    assert checkpoint.latitude == 18.96
    assert checkpoint.longitude == -99.64


def test_optional_checkpoint(db):
    race = create_race(db)

    checkpoint = create_checkpoint(
        db,
        race,
        required=False,
    )

    assert checkpoint.required is False


def test_prevent_race_deletion(db):
    race = create_race(db)

    create_checkpoint(db, race)

    db.delete(race)

    with pytest.raises(IntegrityError):
        db.flush()
