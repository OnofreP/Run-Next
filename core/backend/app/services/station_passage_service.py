"""Capturas manuales de estaciones autorizadas con confirmación idempotente."""

import hashlib
import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Checkpoint, DeviceAssignment, PassageEvent, Race, StationInstallation, SyncReceipt,
)
from app.schemas.station import ManualPassRequest
from app.services.runner_service import RunnerService
from app.services.station_service import StationError, authenticate, digest, normalize_secret, now


def payload_hash(data: ManualPassRequest) -> str:
    canonical = json.dumps(data.model_dump(mode="json"), sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def receipt_response(receipt: SyncReceipt):
    return {
        "status": "CORE_CONFIRMED",
        "message_id": str(receipt.message_id),
        "receipt_id": str(receipt.id),
        "confirmed_at": receipt.confirmed_at.isoformat(),
    }


def record_manual(db: Session, secret: str, data: ManualPassRequest) -> SyncReceipt:
    # Antes de bloquear una carrera, comprobar que la credencial existe.
    known = db.scalar(select(StationInstallation.device_id).where(
        StationInstallation.secret_hash == digest(normalize_secret(secret)),
        StationInstallation.revoked_at.is_(None),
    ))
    if known is None:
        raise StationError(401, "Credencial no reconocida o revocada")

    # Orden idéntico a vinculación: carrera -> dispositivo.
    race = db.scalar(select(Race).where(Race.id == data.race_id)
                     .with_for_update().execution_options(populate_existing=True))
    if race is None:
        raise StationError(404, "Carrera inexistente")
    device = authenticate(db, secret)
    hashed = payload_hash(data)

    receipt = db.scalar(select(SyncReceipt).where(
        SyncReceipt.device_id == device.id,
        SyncReceipt.message_id == data.message_id,
    ))
    if receipt is not None:
        if receipt.message_type != "passage" or receipt.payload_hash != hashed:
            raise StationError(409, "UUID reutilizado con contenido distinto")
        return receipt
    if db.get(PassageEvent, data.message_id) is not None:
        raise StationError(409, "UUID perteneciente a otra captura")

    # La asignación ORIGINAL viaja en el mensaje. No se reemplaza por la
    # asignación actual del equipo al sincronizar luego desde otro checkpoint.
    assignment = db.get(DeviceAssignment, data.assignment_id, populate_existing=True)
    if (assignment is None or assignment.device_id != device.id
            or assignment.race_id != data.race_id
            or assignment.checkpoint_id != data.checkpoint_id):
        raise StationError(403, "La captura no corresponde a una asignación del dispositivo")
    if assignment.capture_mode not in ("manual", "hybrid"):
        raise StationError(403, "La asignación no admite captura manual")

    point = db.get(Checkpoint, data.checkpoint_id, populate_existing=True)
    if point is None or point.race_id != race.id:
        raise StationError(404, "Checkpoint ajeno a la carrera")
    if not point.active and assignment.ended_at is None:
        raise StationError(409, "Checkpoint desactivado; requiere revisión")
    if race.status not in ("active", "finished") or race.started_at is None:
        raise StationError(409, "Carrera sin salida oficial")
    # El desfase es una estimación enviada por la estación, no una prueba de
    # precisión. Solo se usa para verificar límites; conservamos el original.
    reference = data.captured_at + timedelta(milliseconds=data.clock_offset_ms or 0)
    if reference < max(assignment.assigned_at, race.started_at):
        raise StationError(422, "Captura anterior a la asignación o a la salida")
    if reference > now() + timedelta(seconds=2):
        raise StationError(422, "Captura futura; revisar reloj de estación")
    if assignment.ended_at is not None and reference > assignment.ended_at:
        raise StationError(422, "Captura posterior al cierre de la asignación")
    if race.finished_at is not None and reference > race.finished_at:
        raise StationError(422, "Captura posterior al cierre de la carrera")

    # Si el dorsal no estaba inscrito, se crea con la categoría según rango;
    # sin rango queda sin categoría y requiere revisión de resultados.
    runner = RunnerService.get_or_create(db, race.id, data.bib)
    db.add(PassageEvent(
        id=data.message_id, race_id=race.id, runner_id=runner.id,
        checkpoint_id=point.id, device_id=device.id, assignment_id=assignment.id,
        bib=data.bib, source="manual", captured_at=data.captured_at,
        monotonic_ms=data.monotonic_ms, clock_session_id=data.clock_session_id,
        clock_offset_ms=data.clock_offset_ms,
        clock_uncertainty_ms=data.clock_uncertainty_ms,
    ))
    db.flush()
    receipt = SyncReceipt(
        device_id=device.id, message_id=data.message_id, passage_id=data.message_id,
        message_type="passage", payload_hash=hashed, transport="direct",
    )
    db.add(receipt)
    db.flush()
    return receipt
