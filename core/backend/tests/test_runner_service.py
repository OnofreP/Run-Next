from datetime import datetime, timezone
from uuid import uuid4

import pytest

from sqlalchemy import func, select

from app.models import (
    Event,
    Race,
    Category,
    CategoryRange,
    Runner,
)

from app.services.category_service import CategoryService
from app.services.runner_service import RunnerService


def create_race(db, status="active"):
    event = Event(name="Evento de clasificacion")

    db.add(event)
    db.flush()

    now = datetime.now(timezone.utc)

    race = Race(
        event_id=event.id,
        name="10K",
        distance_m=10000,
        status=status,
        started_at=(
            now if status in ("active", "finished")
            else None
        ),
        finished_at=now if status == "finished" else None,
    )

    db.add(race)
    db.flush()

    return race


def create_category(db, race, name, start, end):
    category = Category(
        race_id=race.id,
        name=name,
    )

    db.add(category)
    db.flush()

    category_range = CategoryRange(
        race_id=race.id,
        category_id=category.id,
        bib_from=start,
        bib_to=end,
    )

    db.add(category_range)
    db.flush()

    return category


@pytest.mark.parametrize(
    "value,expected",
    [
        ("125", 125),
        ("00125", 125),
        (" 125 ", 125),
        (125, 125),
        ("1", 1),
        ("999999999", 999999999),
    ],
)
def test_valid_bib(value, expected):
    assert CategoryService.parse_bib(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "ABC",
        "12A",
        "-125",
        "0",
        "000",
        "1000000000",
        "12.5",
        True,
        None,
        125.0,
        "1 25",
    ],
)
def test_invalid_bib(value):
    with pytest.raises(ValueError):
        CategoryService.parse_bib(value)


@pytest.mark.parametrize(
    "bib",
    [101, 125, 150],
)
def test_resolve_category(db, bib):
    race = create_race(db)

    category = create_category(
        db, race, "Libre", 101, 150
    )

    result = CategoryService.resolve_category(
        db, race.id, bib
    )

    assert result == category.id


def test_unassigned_bib(db):
    race = create_race(db)

    create_category(
        db, race, "Libre", 101, 150
    )

    result = CategoryService.resolve_category(
        db, race.id, 999
    )

    assert result is None


def test_automatic_runner(db):
    race = create_race(db)

    category = create_category(
        db, race, "Libre", 101, 150
    )

    runner = RunnerService.get_or_create(
        db, race.id, "00125"
    )

    assert runner.bib == 125
    assert runner.category_id == category.id
    assert runner.name is None
    assert runner.source == "automatic"


def test_runner_without_category(db):
    race = create_race(db)

    runner = RunnerService.get_or_create(
        db, race.id, 999
    )

    assert runner.category_id is None


def test_repeated_runner(db):
    race = create_race(db)

    first = RunnerService.get_or_create(
        db, race.id, "00125"
    )

    second = RunnerService.get_or_create(
        db, race.id, 125
    )

    assert first.id == second.id

    count = db.scalar(
        select(func.count())
        .select_from(Runner)
        .where(
            Runner.race_id == race.id,
            Runner.bib == 125,
        )
    )

    assert count == 1


def test_preserve_existing_runner(db):
    race = create_race(db)

    runner = Runner(
        race_id=race.id,
        bib=125,
        name="Corredor registrado",
        source="manual",
    )

    db.add(runner)
    db.flush()

    result = RunnerService.get_or_create(
        db, race.id, 125
    )

    assert result.id == runner.id
    assert result.name == "Corredor registrado"
    assert result.source == "manual"


def test_category_isolation(db):
    first_race = create_race(db)
    second_race = create_race(db)

    first_category = create_category(
        db, first_race, "Libre", 101, 150
    )

    second_category = create_category(
        db, second_race, "Master", 101, 150
    )

    first = RunnerService.get_or_create(
        db, first_race.id, 125
    )

    second = RunnerService.get_or_create(
        db, second_race.id, 125
    )

    assert first.id != second.id
    assert first.category_id == first_category.id
    assert second.category_id == second_category.id


@pytest.mark.parametrize(
    "status",
    ["pending", "cancelled"],
)
def test_reject_invalid_race_status(db, status):
    race = create_race(db, status=status)

    with pytest.raises(ValueError):
        RunnerService.get_or_create(
            db, race.id, 125
        )


def test_finished_race_offline_sync(db):
    race = create_race(db, status="finished")

    runner = RunnerService.get_or_create(
        db, race.id, 125
    )

    assert runner.bib == 125


def test_nonexistent_race(db):
    with pytest.raises(ValueError):
        RunnerService.get_or_create(
            db, uuid4(), 125
        )
