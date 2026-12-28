from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4

import pytest

from sqlalchemy.exc import IntegrityError

from app.models import (
    Device,
    Route,
    SyncReceipt,
)

from test_passages import create_passage


def create_device(db):
    device = Device(
        name="Dispositivo de sincronizacion",
        type="mobile",
        platform="Android",
    )

    db.add(device)
    db.flush()

    return device


def create_route(db):
    now = datetime.now(timezone.utc)

    route = Route(
        name="Recorrido de sincronizacion",
        distance_m=1000,
        duration_ms=300000,
        started_at=now - timedelta(minutes=5),
        finished_at=now,
        source="mobile",
    )

    db.add(route)
    db.flush()

    return route


def create_passage_receipt(
    db,
    passage=None,
    **changes,
):
    if passage is None:
        passage = create_passage(db)

    values = {
        "device_id": passage.device_id,
        "message_id": passage.id,
        "message_type": "passage",
        "passage_id": passage.id,
        "payload_hash": sha256(
            b"registro de paso"
        ).hexdigest(),
        "transport": "direct",
    }

    values.update(changes)

    receipt = SyncReceipt(**values)

    db.add(receipt)
    db.flush()

    return receipt


def create_route_receipt(
    db,
    route=None,
    device=None,
    **changes,
):
    if route is None:
        route = create_route(db)

    if device is None:
        device = create_device(db)

    values = {
        "device_id": device.id,
        "message_id": route.id,
        "message_type": "route",
        "route_id": route.id,
        "payload_hash": sha256(
            b"recorrido gps"
        ).hexdigest(),
        "transport": "relay",
    }

    values.update(changes)

    receipt = SyncReceipt(**values)

    db.add(receipt)
    db.flush()

    return receipt


def test_create_passage_receipt(db):
    passage = create_passage(db)

    receipt = create_passage_receipt(
        db, passage
    )

    assert receipt.id is not None
    assert receipt.message_id == passage.id
    assert receipt.passage_id == passage.id
    assert receipt.device_id == passage.device_id
    assert receipt.message_type == "passage"
    assert receipt.route_id is None
    assert receipt.confirmed_at is not None


def test_create_route_receipt(db):
    route = create_route(db)

    receipt = create_route_receipt(
        db, route
    )

    assert receipt.message_id == route.id
    assert receipt.route_id == route.id
    assert receipt.message_type == "route"
    assert receipt.passage_id is None
    assert receipt.confirmed_at is not None


@pytest.mark.parametrize(
    "transport",
    ["direct", "relay"],
)
def test_transport_modes(db, transport):
    receipt = create_passage_receipt(
        db,
        transport=transport,
    )

    assert receipt.transport == transport


def test_duplicate_passage_receipt(db):
    passage = create_passage(db)

    create_passage_receipt(db, passage)

    with pytest.raises(IntegrityError) as error:
        create_passage_receipt(db, passage)

    assert error.value.orig.sqlstate == "23505"


def test_duplicate_route_receipt(db):
    route = create_route(db)
    device = create_device(db)

    create_route_receipt(db, route, device)

    with pytest.raises(IntegrityError):
        create_route_receipt(db, route, device)


def test_duplicate_message_different_transport(db):
    passage = create_passage(db)

    create_passage_receipt(
        db,
        passage,
        transport="direct",
    )

    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            passage,
            transport="relay",
        )


def test_duplicate_message_different_hash(db):
    passage = create_passage(db)

    create_passage_receipt(db, passage)

    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            passage,
            payload_hash="a" * 64,
        )


def test_passage_from_another_device(db):
    passage = create_passage(db)
    other = create_device(db)

    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            passage,
            device_id=other.id,
        )


def test_nonexistent_device(db):
    with pytest.raises(IntegrityError):
        create_route_receipt(
            db,
            device_id=uuid4(),
        )


def test_nonexistent_passage(db):
    unknown = uuid4()

    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            passage_id=unknown,
            message_id=unknown,
        )


def test_nonexistent_route(db):
    unknown = uuid4()

    with pytest.raises(IntegrityError):
        create_route_receipt(
            db,
            route_id=unknown,
            message_id=unknown,
        )


@pytest.mark.parametrize(
    "payload_hash",
    [
        "",
        "a" * 63,
        "g" * 64,
        "A" * 64,
        "hash incorrecto",
    ],
)
def test_invalid_payload_hash(db, payload_hash):
    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            payload_hash=payload_hash,
        )


def test_invalid_message_type(db):
    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            message_type="incorrecto",
        )


def test_invalid_transport(db):
    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            transport="incorrecto",
        )


def test_message_id_mismatch(db):
    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            message_id=uuid4(),
        )


def test_passage_without_reference(db):
    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            passage_id=None,
        )


def test_route_without_reference(db):
    with pytest.raises(IntegrityError):
        create_route_receipt(
            db,
            route_id=None,
        )


def test_multiple_references(db):
    route = create_route(db)

    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            route_id=route.id,
        )


def test_wrong_reference_type(db):
    with pytest.raises(IntegrityError):
        create_passage_receipt(
            db,
            message_type="route",
        )


def test_receipt_update_protected(db):
    receipt = create_passage_receipt(db)

    receipt.payload_hash = "b" * 64

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert "inmutable" in str(error.value.orig)


def test_receipt_delete_protected(db):
    receipt = create_passage_receipt(db)

    db.delete(receipt)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert "inmutable" in str(error.value.orig)


def test_prevent_confirmed_route_deletion(db):
    route = create_route(db)

    create_route_receipt(db, route)

    db.delete(route)

    with pytest.raises(IntegrityError):
        db.flush()


def test_prevent_receipt_device_deletion(db):
    device = create_device(db)

    create_route_receipt(db, device=device)

    db.delete(device)

    with pytest.raises(IntegrityError):
        db.flush()
