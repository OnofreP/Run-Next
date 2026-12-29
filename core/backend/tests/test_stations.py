from datetime import timedelta
from secrets import token_hex
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.models import (
    Checkpoint, Device, DeviceAssignment, Event, Race,
    StationInstallation, StationPairingCode,
)
from app.schemas.station import StationPairRequest
from app.services import station_service as service


@pytest.fixture
def context(db):
    event = Event(name=f"Estaciones de prueba {uuid4()}", status="draft")
    db.add(event)
    db.flush()
    race = Race(event_id=event.id, name="5 km", distance_m=5000, status="pending")
    db.add(race)
    db.flush()
    points = [
        Checkpoint(race_id=race.id, name=f"CP {i}", position=i + 1,
                   type="intermediate", capture_mode="manual")
        for i in range(2)
    ]
    db.add_all(points)
    db.flush()
    return race, points


def request(code, **changes):
    return StationPairRequest(**{
        "code": code,
        "installation_id": uuid4(),
        "device_secret": token_hex(32),
        "name": "Equipo de pruebas",
        "type": "mobile",
        "platform": "android",
        "app_version": "1.0.0",
        **changes,
    })


def error(status, operation):
    with pytest.raises(service.StationError) as exc:
        operation()
    assert exc.value.status_code == status


def test_single_use_and_safe_retry(db, context):
    race, points = context
    code, raw = service.issue_code(db, race.id, points[0].id)
    data = request(raw)
    device, assignment = service.redeem_code(db, data)
    same_device, same_assignment = service.redeem_code(db, data)
    assert same_device.id == device.id
    assert same_assignment.id == assignment.id
    assert code.used_at is not None
    assert code.assignment_id == assignment.id
    assert code.code_hash != raw
    install = db.get(StationInstallation, data.installation_id)
    assert install.secret_hash != data.device_secret.get_secret_value()
    assert install.device_id == device.id
    error(409, lambda: service.redeem_code(db, request(raw)))
    assert db.scalar(select(func.count()).select_from(DeviceAssignment)
                     .where(DeviceAssignment.device_id == device.id)) == 1


def test_retry_after_expiry_does_not_reopen_code(db, context, monkeypatch):
    race, points = context
    code, raw = service.issue_code(db, race.id, points[0].id, minutes=1)
    data = request(raw)
    device, assignment = service.redeem_code(db, data)
    monkeypatch.setattr(service, "now", lambda: code.expires_at + timedelta(seconds=1))
    assert service.redeem_code(db, data)[1].id == assignment.id
    error(409, lambda: service.redeem_code(db, request(raw)))


def test_expired_unused_code(db, context, monkeypatch):
    race, points = context
    code, raw = service.issue_code(db, race.id, points[0].id, minutes=1)
    monkeypatch.setattr(service, "now", lambda: code.expires_at)
    error(410, lambda: service.redeem_code(db, request(raw)))
    assert code.used_at is None


def test_revoked_unused_code(db, context):
    race, points = context
    code, raw = service.issue_code(db, race.id, points[0].id)
    service.revoke_code(db, code.id)
    error(410, lambda: service.redeem_code(db, request(raw)))
    assert code.used_at is None


def test_two_installations_one_checkpoint_two_codes(db, context):
    race, points = context
    _, first = service.issue_code(db, race.id, points[0].id)
    _, second = service.issue_code(db, race.id, points[0].id)
    a, aa = service.redeem_code(db, request(first))
    b, ba = service.redeem_code(db, request(second, type="tablet"))
    assert a.id != b.id and aa.id != ba.id
    assert aa.checkpoint_id == ba.checkpoint_id


def test_device_reassignment_preserves_identity_and_history(db, context):
    race, points = context
    _, first = service.issue_code(db, race.id, points[0].id)
    invitation, second = service.issue_code(db, race.id, points[1].id)
    data = request(first)
    device, old = service.redeem_code(db, data)
    new_data = request(second, installation_id=data.installation_id,
                       device_secret=data.device_secret.get_secret_value())
    error(409, lambda: service.redeem_code(db, new_data))
    assert invitation.used_at is None
    service.end_assignment(db, old.id)
    same, new = service.redeem_code(db, new_data)
    assert same.id == device.id and new.id != old.id
    assert old.ended_at is not None and old.checkpoint_id == points[0].id
    assert new.checkpoint_id == points[1].id
    assert service.active_assignment(db, device.id).id == new.id
    error(409, lambda: service.redeem_code(db, data))


def test_wrong_secret_does_not_consume_code(db, context):
    race, points = context
    _, first = service.issue_code(db, race.id, points[0].id)
    second, raw = service.issue_code(db, race.id, points[1].id)
    data = request(first)
    _, old = service.redeem_code(db, data)
    service.end_assignment(db, old.id)
    error(401, lambda: service.redeem_code(db, request(
        raw, installation_id=data.installation_id,
    )))
    assert second.used_at is None


def test_secret_cannot_be_shared_between_installations(db, context):
    race, points = context
    _, first = service.issue_code(db, race.id, points[0].id)
    second, raw = service.issue_code(db, race.id, points[1].id)
    data = request(first)
    service.redeem_code(db, data)
    error(409, lambda: service.redeem_code(db, request(
        raw, device_secret=data.device_secret.get_secret_value(),
    )))
    assert second.used_at is None


def test_revocation_blocks_future_requests_and_retains_assignment(db, context):
    race, points = context
    _, raw = service.issue_code(db, race.id, points[0].id)
    data = request(raw)
    device, assignment = service.redeem_code(db, data)
    service.revoke_installation(db, device.id)
    error(403, lambda: service.authenticate(db, data.device_secret.get_secret_value()))
    assert device.active is False
    assert assignment.ended_at is not None
    assert db.get(StationInstallation, data.installation_id).revoked_at is not None


def test_config_uses_authenticated_assignment(db, context):
    race, points = context
    _, raw = service.issue_code(db, race.id, points[0].id)
    data = request(raw)
    device, assignment = service.redeem_code(db, data)
    authenticated = service.authenticate(db, data.device_secret.get_secret_value())
    config = service.station_config(db, authenticated, service.active_assignment(db, device.id))
    assert config["device_id"] == str(device.id)
    assert config["assignment"]["checkpoint_id"] == str(points[0].id)
    assert config["assignment"]["assignment_id"] == str(assignment.id)
    assert config["assignment"]["race_status"] == "pending"
    assert "secret" not in str(config).lower()
    service.end_assignment(db, assignment.id)
    assert service.station_config(db, device, service.active_assignment(db, device.id))["assignment"] is None


def test_wrong_checkpoint_and_mode(db, context):
    race, points = context
    error(404, lambda: service.issue_code(db, race.id, uuid4()))
    error(409, lambda: service.issue_code(db, race.id, points[0].id, mode="camera"))
    points[0].active = False
    db.flush()
    error(409, lambda: service.issue_code(db, race.id, points[0].id))


def test_race_closed_after_issuance(db, context):
    race, points = context
    invite, raw = service.issue_code(db, race.id, points[0].id)
    race.status = "cancelled"
    db.flush()
    error(409, lambda: service.redeem_code(db, request(raw)))
    assert invite.used_at is None


def test_used_code_cannot_be_revoked(db, context):
    race, points = context
    invite, raw = service.issue_code(db, race.id, points[0].id)
    service.redeem_code(db, request(raw))
    error(409, lambda: service.revoke_code(db, invite.id))


def test_unknown_or_bad_credentials(db, context):
    error(401, lambda: service.redeem_code(db, request("INVALIDO")))
    error(401, lambda: service.authenticate(db, token_hex(32)))
    error(401, lambda: service.authenticate(db, "invalid"))


def test_code_entropy_and_format(db, context):
    race, points = context
    codes = [service.issue_code(db, race.id, points[0].id)[1] for _ in range(20)]
    assert len(set(codes)) == 20
    assert all(len(service.normalize_code(raw)) == 20 for raw in codes)


def test_no_public_administration_and_no_secrets_in_validation():
    # Pruebas HTTP sin tocar la conexión PostgreSQL de producción.
    import asyncio
    import httpx
    from app.station_api import app

    async def exercise():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://station") as client:
            assert (await client.get("/station/v1/health")).status_code == 403
        async with httpx.AsyncClient(transport=transport, base_url="https://station") as client:
            health = await client.get("/station/v1/health")
            assert health.status_code == 200
            assert health.headers["Cache-Control"] == "no-store"
            assert (await client.post("/station/v1/issue", json={})).status_code == 404
            assert (await client.get("/station/v1/config")).status_code == 401
            bad = await client.post("/station/v1/pair", json={"device_secret": ["PRIVATE_VALUE"]})
            assert bad.status_code == 422 and "PRIVATE_VALUE" not in bad.text

    asyncio.run(exercise())
