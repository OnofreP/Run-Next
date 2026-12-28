from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.field_test import (
    PassPayload, RoutePayload, checkpoints, create_field, now,
    record_pass, record_route, start_race, finish_race,
)
from app.models import PassageEvent, Race, RoutePoint, SyncReceipt


def setup(db):
    config = create_field(db)
    return (
        UUID(config["race_id"]),
        UUID(config["devices"]["tablet"]["id"]),
        UUID(config["devices"]["telefono"]["id"]),
    )


def route_payload():
    start = now() - timedelta(seconds=2)
    data = [
        {"latitude": 18.9 + i * 0.001, "longitude": -99.6,
         "recorded_at": start + timedelta(milliseconds=i * 100)}
        for i in range(4)
    ]
    return RoutePayload(
        message_id=uuid4(), name="Prueba GPS", distance_m=333,
        duration_ms=300, started_at=start, finished_at=data[-1]["recorded_at"],
        points=data, markers=[{**p, "distance_m": i * 111} for i, p in enumerate(data)]
    )


def test_route_creates_checkpoint_plan(db):
    race, _, phone = setup(db)
    assert not checkpoints(db, race)
    with pytest.raises(HTTPException):
        start_race(db, race)
    payload = route_payload()
    receipt = record_route(db, race, phone, payload)
    assert record_route(db, race, phone, payload).id == receipt.id
    assert db.get(Race, race).route_id == payload.message_id
    assert db.get(Race, race).status == "pending"
    assert len(list(db.scalars(select(RoutePoint).where(RoutePoint.route_id == payload.message_id)))) == 4
    assert [cp.name for cp in checkpoints(db, race)] == ["Salida", "Checkpoint 1", "Checkpoint 2", "Meta"]
    assert checkpoints(db, race)[-1].distance_m == 333
    assert len(list(db.scalars(select(SyncReceipt).where(SyncReceipt.device_id == phone)))) == 1
    with pytest.raises(HTTPException) as error:
        record_route(db, race, phone, payload.model_copy(update={"distance_m": 335}))
    assert error.value.status_code == 409


def test_both_devices_pass_offline_reverse_sync(db):
    race, tablet, phone = setup(db)
    record_route(db, race, phone, route_payload())
    start = start_race(db, race).started_at
    points = checkpoints(db, race)
    # Simulamos que llega primero la meta de la tablet y la salida del
    # celular despues. No se confunde el orden de llegada con el recorrido.
    for device in (tablet, phone):
        for index, cp in reversed(list(enumerate(points))):
            payload = PassPayload(message_id=uuid4(), checkpoint_id=cp.id,
                                  captured_at=start + timedelta(milliseconds=index * 100))
            receipt = record_pass(db, race, device, payload)
            assert record_pass(db, race, device, payload).id == receipt.id
    stored = list(db.scalars(select(PassageEvent).where(PassageEvent.race_id == race)))
    assert len(stored) == 8
    assert len({p.checkpoint_id for p in stored}) == 4
    assert all(p.bib == 1 for p in stored)
    assert db.get(Race, race).status == "active"
    # En produccion el operador cerrara despues de recibir los datos.
    # Esperamos a que los timestamps simulados ya hayan sucedido.
    import time
    time.sleep(0.35)
    assert finish_race(db, race).status == "finished"


def test_requires_start_and_rejects_new_uuid_on_same_device(db):
    race, tablet, phone = setup(db)
    record_route(db, race, phone, route_payload())
    cp = checkpoints(db, race)[0]
    payload = PassPayload(message_id=uuid4(), checkpoint_id=cp.id, captured_at=now())
    with pytest.raises(HTTPException) as error:
        record_pass(db, race, tablet, payload)
    assert error.value.status_code == 409
    start_race(db, race)
    payload = payload.model_copy(update={"captured_at": now()})
    record_pass(db, race, tablet, payload)
    with pytest.raises(HTTPException) as error:
        record_pass(db, race, tablet, payload.model_copy(update={"message_id": uuid4()}))
    assert error.value.status_code == 409
    # El otro dispositivo si puede corroborar el mismo punto.
    record_pass(db, race, phone, payload.model_copy(update={"message_id": uuid4()}))
    with pytest.raises(HTTPException) as error:
        finish_race(db, race)
    assert error.value.status_code == 409
