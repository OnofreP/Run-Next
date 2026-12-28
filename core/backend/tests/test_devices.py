from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    Event,
    Race,
    Checkpoint,
    Device,
    DeviceAssignment,
)


def create_checkpoint(db):
    event = Event(name="Evento de dispositivos")
    db.add(event)
    db.flush()

    race = Race(
        event_id=event.id,
        name="10K",
        distance_m=10000,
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
    db.add(checkpoint)
    db.flush()

    return checkpoint


def create_device(db, **changes):
    values = {
        "name": "Samsung A16",
        "type": "mobile",
        "platform": "Android",
    }
    values.update(changes)

    device = Device(**values)
    db.add(device)
    db.flush()

    return device


def create_assignment(db, device, checkpoint, **changes):
    values = {
        "device_id": device.id,
        "race_id": checkpoint.race_id,
        "checkpoint_id": checkpoint.id,
    }
    values.update(changes)

    assignment = DeviceAssignment(**values)
    db.add(assignment)
    db.flush()

    return assignment


@pytest.mark.parametrize(
    "device_type",
    ["core", "mobile", "tablet", "station"],
)
def test_device_types(db, device_type):
    device = create_device(db, type=device_type)

    assert device.id is not None
    assert device.type == device_type
    assert device.active is True


def test_preserve_device_uuid(db):
    device_id = uuid4()
    device = create_device(db, id=device_id)

    assert device.id == device_id


def test_invalid_device_type(db):
    with pytest.raises(IntegrityError):
        create_device(db, type="incorrecto")


def test_empty_device_name(db):
    with pytest.raises(IntegrityError):
        create_device(db, name="   ")


def test_create_assignment(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    assignment = create_assignment(
        db, device, checkpoint
    )

    assert assignment.device_id == device.id
    assert assignment.race_id == checkpoint.race_id
    assert assignment.checkpoint_id == checkpoint.id
    assert assignment.capture_mode == "manual"
    assert assignment.ended_at is None


def test_multiple_devices_same_checkpoint(db):
    checkpoint = create_checkpoint(db)

    first = create_device(db)
    second = create_device(
        db,
        name="Galaxy Tab A7 Lite",
        type="tablet",
    )

    first_assignment = create_assignment(
        db, first, checkpoint
    )
    second_assignment = create_assignment(
        db, second, checkpoint
    )

    assert first_assignment.id != second_assignment.id


def test_duplicate_active_assignment(db):
    device = create_device(db)

    first = create_checkpoint(db)
    second = create_checkpoint(db)

    create_assignment(db, device, first)

    with pytest.raises(IntegrityError):
        create_assignment(db, device, second)


def test_reassign_device(db):
    device = create_device(db)

    first = create_checkpoint(db)
    second = create_checkpoint(db)

    previous = create_assignment(db, device, first)

    previous.ended_at = datetime.now(timezone.utc)
    db.flush()

    current = create_assignment(db, device, second)

    assert previous.id != current.id
    assert previous.ended_at is not None
    assert current.ended_at is None


def test_checkpoint_from_another_race(db):
    device = create_device(db)

    first = create_checkpoint(db)
    second = create_checkpoint(db)

    with pytest.raises(IntegrityError):
        create_assignment(
            db,
            device,
            first,
            race_id=second.race_id,
        )


def test_nonexistent_device(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    with pytest.raises(IntegrityError):
        create_assignment(
            db,
            device,
            checkpoint,
            device_id=uuid4(),
        )


def test_nonexistent_checkpoint(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    with pytest.raises(IntegrityError):
        create_assignment(
            db,
            device,
            checkpoint,
            checkpoint_id=uuid4(),
        )


@pytest.mark.parametrize(
    "mode",
    ["manual", "camera", "hybrid"],
)
def test_capture_modes(db, mode):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    assignment = create_assignment(
        db,
        device,
        checkpoint,
        capture_mode=mode,
    )

    assert assignment.capture_mode == mode


def test_invalid_capture_mode(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    with pytest.raises(IntegrityError):
        create_assignment(
            db,
            device,
            checkpoint,
            capture_mode="incorrecto",
        )


def test_invalid_assignment_dates(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    now = datetime.now(timezone.utc)

    with pytest.raises(IntegrityError):
        create_assignment(
            db,
            device,
            checkpoint,
            assigned_at=now,
            ended_at=now - timedelta(seconds=1),
        )


def test_prevent_device_deletion(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    create_assignment(db, device, checkpoint)

    db.delete(device)

    with pytest.raises(IntegrityError):
        db.flush()


def test_prevent_checkpoint_deletion(db):
    device = create_device(db)
    checkpoint = create_checkpoint(db)

    create_assignment(db, device, checkpoint)

    db.delete(checkpoint)

    with pytest.raises(IntegrityError):
        db.flush()
