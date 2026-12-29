from datetime import timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from app.models import (
    Category, CategoryRange, Checkpoint, Event, PassageEvent, Race,
    Route, Runner, SyncReceipt,
)
from app.schemas.station import ManualPassRequest
from app.services import station_service as stations
from app.services.race_clock_service import clone_test_race, start_race, close_race
from app.services.station_passage_service import record_manual, receipt_response
from test_stations import request, error


@pytest.fixture
def setup_race(db):
    instant = stations.now()
    event = Event(name=f"Capturas {uuid4()}", status="draft")
    route = Route(name="Ruta de prueba", distance_m=1000, duration_ms=1000,
                  started_at=instant - timedelta(seconds=1), finished_at=instant)
    db.add_all([event, route])
    db.flush()
    race = Race(event_id=event.id, route_id=route.id, name="Prueba",
                distance_m=1000, status="pending")
    db.add(race)
    db.flush()
    points = [
        Checkpoint(race_id=race.id, name=name, position=pos,
                   type=kind, distance_m=pos * 500, capture_mode="manual")
        for pos, (name, kind) in enumerate([
            ("Salida", "start"), ("CP1", "intermediate"), ("Meta", "finish")
        ])
    ]
    category = Category(race_id=race.id, name="A")
    db.add_all([*points, category])
    db.flush()
    db.add(CategoryRange(race_id=race.id, category_id=category.id,
                         bib_from=1, bib_to=50))
    db.flush()
    return race, points, category


def pair(db, race, point, **kwargs):
    _, raw = stations.issue_code(db, race.id, point.id)
    data = request(raw, **kwargs)
    device, assignment = stations.redeem_code(db, data)
    return data, device, assignment


def secret(data):
    return data.device_secret.get_secret_value()


def payload(assignment, **changes):
    return ManualPassRequest(**{
        "message_id": uuid4(), "race_id": assignment.race_id,
        "checkpoint_id": assignment.checkpoint_id, "assignment_id": assignment.id,
        "bib": 12, "captured_at": stations.now(),
        "monotonic_ms": 100, "clock_session_id": uuid4(),
        **changes,
    })


def test_manual_receipt_and_repeated_observation(db, setup_race):
    race, points, category = setup_race
    data, device, assignment = pair(db, race, points[1])
    config = stations.station_config(db, device, assignment)
    assert config["assignment"]["category_ranges"][0]["category_name"] == "A"
    start_race(db, race.id)
    capture = payload(assignment)
    first = record_manual(db, secret(data), capture)
    again = record_manual(db, secret(data), capture)
    assert first.id == again.id
    assert receipt_response(again)["status"] == "CORE_CONFIRMED"
    observed = db.get(PassageEvent, capture.message_id)
    assert observed.captured_at == capture.captured_at
    assert observed.monotonic_ms == capture.monotonic_ms
    assert observed.device_id == device.id
    assert db.get(Runner, observed.runner_id).category_id == category.id
    error(409, lambda: record_manual(db, secret(data), capture.model_copy(update={"bib": 13})))
    second = payload(assignment)
    record_manual(db, secret(data), second)
    assert db.get(PassageEvent, second.message_id).runner_id == observed.runner_id
    assert db.scalar(select(func.count()).select_from(SyncReceipt)
                     .where(SyncReceipt.device_id == device.id)) == 2


def test_different_devices_same_dorsal(db, setup_race):
    race, points, _ = setup_race
    a, _, aa = pair(db, race, points[1])
    b, _, bb = pair(db, race, points[1], type="tablet")
    start_race(db, race.id)
    one, two = payload(aa, bib=999), payload(bb, bib=999)
    error(403, lambda: record_manual(db, secret(b), one))
    record_manual(db, secret(a), one)
    record_manual(db, secret(b), two)
    first, second = db.get(PassageEvent, one.message_id), db.get(PassageEvent, two.message_id)
    assert first.runner_id == second.runner_id and first.device_id != second.device_id
    assert db.get(Runner, first.runner_id).category_id is None


def test_historical_assignment_after_reassignment_and_close(db, setup_race):
    race, points, _ = setup_race
    data, device, original = pair(db, race, points[1])
    start_race(db, race.id)
    capture = payload(original)
    stations.end_assignment(db, original.id)
    _, same, new = pair(db, race, points[2], installation_id=data.installation_id,
                       device_secret=secret(data))
    assert same.id == device.id and new.id != original.id
    close_race(db, race.id)
    record_manual(db, secret(data), capture)
    stored = db.get(PassageEvent, capture.message_id)
    assert stored.assignment_id == original.id
    assert stored.checkpoint_id == points[1].id
    late = payload(new, captured_at=race.finished_at + timedelta(milliseconds=1))
    error(422, lambda: record_manual(db, secret(data), late))


def test_rejected_capture_has_no_receipt(db, setup_race):
    race, points, _ = setup_race
    data, device, assignment = pair(db, race, points[1])
    before = payload(assignment)
    error(409, lambda: record_manual(db, secret(data), before))
    start_race(db, race.id)
    error(422, lambda: record_manual(db, secret(data), before))
    future = payload(assignment, captured_at=stations.now() + timedelta(minutes=2))
    error(422, lambda: record_manual(db, secret(data), future))
    bad = payload(assignment, checkpoint_id=points[2].id)
    error(403, lambda: record_manual(db, secret(data), bad))
    assert db.scalar(select(func.count()).select_from(SyncReceipt)
                     .where(SyncReceipt.device_id == device.id)) == 0
    stations.revoke_installation(db, device.id)
    error(401, lambda: record_manual(db, secret(data), payload(assignment)))


def test_clone_reuses_route_not_history(db, setup_race):
    source, points, _ = setup_race
    start_race(db, source.id)
    close_race(db, source.id)
    new = clone_test_race(db, source.id)
    assert new.id != source.id and source.status == "finished"
    assert new.route_id == source.route_id and new.status == "pending"
    cloned = list(db.scalars(select(Checkpoint).where(Checkpoint.race_id == new.id)
                            .order_by(Checkpoint.position)))
    assert [p.name for p in cloned] == [p.name for p in points]
    assert all(a.id != b.id for a, b in zip(points, cloned))
    assert db.scalar(select(func.count()).select_from(CategoryRange)
                     .where(CategoryRange.race_id == new.id)) == 2
    start_race(db, new.id)
    assert new.status == "active"


def test_schema_rejects_invalid_clock_and_bib(db, setup_race):
    race, points, _ = setup_race
    _, _, assignment = pair(db, race, points[1])
    for changes in ({"bib": 0}, {"bib": "12"}, {"bib": True},
                    {"clock_session_id": None}, {"clock_offset_ms": 20},
                    {"captured_at": "2026-12-28T12:00:00"}):
        with pytest.raises(ValidationError):
            payload(assignment, **changes)
