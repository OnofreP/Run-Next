from uuid import uuid4

import pytest

from sqlalchemy.exc import IntegrityError

from app.models import (
    Event,
    Race,
    Category,
    CategoryRange,
    Runner,
)


def create_race(db):
    event = Event(name="Evento de categorias")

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


def create_category(db, race, name="Libre"):
    category = Category(
        race_id=race.id,
        name=name,
    )

    db.add(category)
    db.flush()

    return category


def create_range(db, category, start, end, **changes):
    values = {
        "race_id": category.race_id,
        "category_id": category.id,
        "bib_from": start,
        "bib_to": end,
    }

    values.update(changes)

    category_range = CategoryRange(**values)

    db.add(category_range)
    db.flush()

    return category_range


def create_runner(db, race, bib=125, **changes):
    values = {
        "race_id": race.id,
        "bib": bib,
    }

    values.update(changes)

    runner = Runner(**values)

    db.add(runner)
    db.flush()

    return runner


def test_create_category(db):
    race = create_race(db)
    category = create_category(db, race)

    assert category.id is not None
    assert category.race_id == race.id


def test_duplicate_category_name(db):
    race = create_race(db)

    create_category(db, race, "Libre")

    with pytest.raises(IntegrityError):
        create_category(db, race, " LIBRE ")


def test_empty_category_name(db):
    race = create_race(db)

    with pytest.raises(IntegrityError):
        create_category(db, race, "   ")


def test_create_range(db):
    race = create_race(db)
    category = create_category(db, race)

    result = create_range(db, category, 1, 50)

    assert result.bib_from == 1
    assert result.bib_to == 50


def test_multiple_ranges_same_category(db):
    race = create_race(db)
    category = create_category(db, race)

    first = create_range(db, category, 1, 50)
    second = create_range(db, category, 101, 150)

    assert first.id != second.id


def test_adjacent_ranges(db):
    race = create_race(db)

    first = create_category(db, race, "Libre")
    second = create_category(db, race, "Master")

    create_range(db, first, 1, 50)
    create_range(db, second, 51, 100)


@pytest.mark.parametrize(
    "start,end",
    [
        (40, 80),
        (50, 100),
        (10, 20),
        (1, 50),
        (1, 100),
    ],
)
def test_overlapping_ranges(db, start, end):
    race = create_race(db)

    first = create_category(db, race, "Libre")
    second = create_category(db, race, "Master")

    create_range(db, first, 1, 50)

    with pytest.raises(IntegrityError) as error:
        create_range(db, second, start, end)

    # PostgreSQL: exclusion_violation.
    assert error.value.orig.sqlstate == "23P01"


def test_overlap_same_category(db):
    race = create_race(db)
    category = create_category(db, race)

    create_range(db, category, 1, 50)

    with pytest.raises(IntegrityError) as error:
        create_range(db, category, 25, 75)

    assert error.value.orig.sqlstate == "23P01"


def test_same_range_different_races(db):
    first_race = create_race(db)
    second_race = create_race(db)

    first = create_category(db, first_race)
    second = create_category(db, second_race)

    create_range(db, first, 1, 50)
    create_range(db, second, 1, 50)


@pytest.mark.parametrize(
    "start,end",
    [
        (0, 50),
        (-1, 50),
        (100, 50),
        (1, 1000000000),
    ],
)
def test_invalid_range(db, start, end):
    race = create_race(db)
    category = create_category(db, race)

    with pytest.raises(IntegrityError):
        create_range(db, category, start, end)


def test_range_from_another_race(db):
    first_race = create_race(db)
    second_race = create_race(db)

    category = create_category(db, first_race)

    with pytest.raises(IntegrityError):
        create_range(
            db,
            category,
            1,
            50,
            race_id=second_race.id,
        )


def test_runner_without_name(db):
    race = create_race(db)
    runner = create_runner(db, race)

    assert runner.name is None
    assert runner.category_id is None
    assert runner.source == "automatic"


def test_runner_with_category(db):
    race = create_race(db)
    category = create_category(db, race)

    runner = create_runner(
        db,
        race,
        category_id=category.id,
    )

    assert runner.category_id == category.id


def test_duplicate_bib(db):
    race = create_race(db)

    create_runner(db, race, bib=125)

    with pytest.raises(IntegrityError):
        create_runner(db, race, bib=125)


def test_same_bib_different_races(db):
    first_race = create_race(db)
    second_race = create_race(db)

    first = create_runner(db, first_race, bib=125)
    second = create_runner(db, second_race, bib=125)

    assert first.id != second.id


def test_runner_category_from_another_race(db):
    first_race = create_race(db)
    second_race = create_race(db)

    category = create_category(db, first_race)

    with pytest.raises(IntegrityError):
        create_runner(
            db,
            second_race,
            category_id=category.id,
        )


@pytest.mark.parametrize(
    "bib",
    [0, -1, 1000000000],
)
def test_invalid_bib(db, bib):
    race = create_race(db)

    with pytest.raises(IntegrityError):
        create_runner(db, race, bib=bib)


def test_invalid_runner_source(db):
    race = create_race(db)

    with pytest.raises(IntegrityError):
        create_runner(
            db,
            race,
            source="incorrecto",
        )


def test_runner_without_race(db):
    race = create_race(db)

    with pytest.raises(IntegrityError):
        create_runner(
            db,
            race,
            race_id=uuid4(),
        )


def test_prevent_category_deletion(db):
    race = create_race(db)
    category = create_category(db, race)

    create_range(db, category, 1, 50)

    db.delete(category)

    with pytest.raises(IntegrityError):
        db.flush()
