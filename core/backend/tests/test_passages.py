from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.models import (
    Event,
    Race,
    Checkpoint,
    Device,
    DeviceAssignment,
    Runner,
    PassageEvent,
    PassageCorrection,
)


def create_context(db):
    now = datetime.now(timezone.utc)

    event = Event(name="Evento de cronometraje")
    db.add(event)
    db.flush()

    race = Race(
        event_id=event.id,
        name="10K",
        distance_m=10000,
        status="active",
        started_at=now,
    )
    db.add(race)
    db.flush()

    checkpoint = Checkpoint(
        race_id=race.id,
        name="Checkpoint 1",
        position=1,
        type="intermediate",
        distance_m=2500,
    )

    device = Device(
        name="Samsung A16",
        type="mobile",
    )

    runner = Runner(
        race_id=race.id,
        bib=125,
    )

    db.add_all([checkpoint, device, runner])
    db.flush()

    assignment = DeviceAssignment(
        race_id=race.id,
        checkpoint_id=checkpoint.id,
        device_id=device.id,
        assigned_at=now,
    )
    db.add(assignment)
    db.flush()

    return {
        "race_id": race.id,
        "runner_id": runner.id,
        "checkpoint_id": checkpoint.id,
        "device_id": device.id,
        "assignment_id": assignment.id,
        "bib": runner.bib,
        "source": "manual",
        "captured_at": now + timedelta(seconds=10),
    }


def create_passage(db, context=None, **changes):
    if context is None:
        context = create_context(db)

    values = {
        "id": uuid4(),
        **context,
    }

    values.update(changes)

    passage = PassageEvent(**values)
    db.add(passage)
    db.flush()

    return passage


def create_correction(db, passage, **changes):
    values = {
        "race_id": passage.race_id,
        "passage_id": passage.id,
        "action": "invalidate",
        "reason": "Revision del operador",
        "operator_name": "Operador de pruebas",
    }

    values.update(changes)

    correction = PassageCorrection(**values)
    db.add(correction)
    db.flush()

    return correction


def test_create_passage(db):
    passage = create_passage(db)

    assert passage.id is not None
    assert passage.bib == 125
    assert passage.source == "manual"
    assert passage.received_at is not None


def test_preserve_original_uuid(db):
    event_id = uuid4()

    passage = create_passage(db, id=event_id)

    assert passage.id == event_id


def test_preserve_original_capture_time(db):
    captured_at = (
        datetime.now(timezone.utc)
        - timedelta(hours=2)
    )

    passage = create_passage(
        db,
        captured_at=captured_at,
    )

    assert passage.captured_at == captured_at
    assert passage.received_at > captured_at


def test_duplicate_event_uuid(db):
    context = create_context(db)
    event_id = uuid4()

    create_passage(db, context, id=event_id)

    with pytest.raises(IntegrityError) as error:
        create_passage(db, context, id=event_id)

    assert error.value.orig.sqlstate == "23505"


def test_multiple_captures_same_runner(db):
    context = create_context(db)

    first = create_passage(db, context)
    second = create_passage(db, context)

    assert first.id != second.id

    count = db.scalar(
        select(func.count())
        .select_from(PassageEvent)
        .where(
            PassageEvent.runner_id == first.runner_id
        )
    )

    assert count == 2


def test_bib_runner_mismatch(db):
    with pytest.raises(IntegrityError):
        create_passage(db, bib=128)


@pytest.mark.parametrize(
    "field",
    [
        "race_id",
        "runner_id",
        "checkpoint_id",
        "device_id",
        "assignment_id",
    ],
)
def test_invalid_capture_context(db, field):
    context = create_context(db)

    with pytest.raises(IntegrityError):
        create_passage(
            db,
            context,
            **{field: uuid4()},
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"source": "incorrecto"},
        {"confidence": -0.1},
        {"confidence": 1.1},
        {"confidence": float("nan")},
        {"clock_uncertainty_ms": -1},
        {"monotonic_ms": -1,
         "clock_session_id": uuid4()},
        {"monotonic_ms": 100},
        {"clock_session_id": uuid4()},
    ],
)
def test_invalid_passage_values(db, changes):
    with pytest.raises(IntegrityError):
        create_passage(db, **changes)


def test_camera_capture(db):
    passage = create_passage(
        db,
        source="camera",
        confidence=0.95,
    )

    assert passage.source == "camera"
    assert passage.confidence == 0.95


def test_monotonic_clock(db):
    session_id = uuid4()

    passage = create_passage(
        db,
        monotonic_ms=125000,
        clock_session_id=session_id,
        clock_offset_ms=-50,
        clock_uncertainty_ms=20,
    )

    assert passage.monotonic_ms == 125000
    assert passage.clock_session_id == session_id
    assert passage.clock_offset_ms == -50
    assert passage.clock_uncertainty_ms == 20


def test_invalidate_passage(db):
    passage = create_passage(db)

    correction = create_correction(db, passage)

    assert correction.action == "invalidate"
    assert correction.passage_id == passage.id


def test_restore_passage(db):
    passage = create_passage(db)

    create_correction(db, passage)

    correction = create_correction(
        db,
        passage,
        action="restore",
    )

    assert correction.action == "restore"


def test_correct_runner(db):
    passage = create_passage(db)

    runner = Runner(
        race_id=passage.race_id,
        bib=128,
    )

    db.add(runner)
    db.flush()

    correction = create_correction(
        db,
        passage,
        action="change_runner",
        corrected_runner_id=runner.id,
    )

    assert correction.corrected_runner_id == runner.id
    assert passage.bib == 125


def test_correct_time(db):
    passage = create_passage(db)

    original = passage.captured_at
    corrected = original - timedelta(seconds=2)

    correction = create_correction(
        db,
        passage,
        action="change_time",
        corrected_at=corrected,
    )

    assert correction.corrected_at == corrected
    assert passage.captured_at == original


@pytest.mark.parametrize(
    "changes",
    [
        {"action": "incorrecto"},
        {"reason": "   "},
        {"operator_name": "   "},
        {"action": "change_runner"},
        {"action": "change_time"},
        {"corrected_at": datetime.now(timezone.utc)},
        {"corrected_runner_id": uuid4()},
    ],
)
def test_invalid_correction(db, changes):
    passage = create_passage(db)

    with pytest.raises(IntegrityError):
        create_correction(db, passage, **changes)


def test_correction_runner_another_race(db):
    passage = create_passage(db)
    other = create_context(db)

    with pytest.raises(IntegrityError):
        create_correction(
            db,
            passage,
            action="change_runner",
            corrected_runner_id=other["runner_id"],
        )


def test_correction_another_race(db):
    passage = create_passage(db)
    other = create_context(db)

    with pytest.raises(IntegrityError):
        create_correction(
            db,
            passage,
            race_id=other["race_id"],
        )


def test_passage_update_protected(db):
    passage = create_passage(db)

    passage.captured_at -= timedelta(seconds=5)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert "inmutable" in str(error.value.orig)


def test_passage_delete_protected(db):
    passage = create_passage(db)

    db.delete(passage)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert "inmutable" in str(error.value.orig)


def test_correction_update_protected(db):
    passage = create_passage(db)
    correction = create_correction(db, passage)

    correction.reason = "Modificar historial"

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert "inmutable" in str(error.value.orig)


def test_correction_delete_protected(db):
    passage = create_passage(db)
    correction = create_correction(db, passage)

    db.delete(correction)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert "inmutable" in str(error.value.orig)
