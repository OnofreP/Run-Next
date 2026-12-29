"""Gestión transaccional de credenciales y asignaciones de campo.

Los servicios no hacen commit; la API/CLI constituye la frontera de transacción.
El código autoriza una asignación, no es la credencial permanente del dispositivo.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Category, CategoryRange, Checkpoint, Device, DeviceAssignment, Race,
    StationInstallation, StationPairingCode,
)
from app.schemas.station import StationPairRequest


CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_SIZE = 20
MODES = {"manual", "camera", "hybrid"}


class StationError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code


def now():
    return datetime.now(timezone.utc)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def normalize_code(value: str) -> str:
    # Un código de 20 caracteres aleatorios (aprox. 99 bits).
    if len(value) > 40:
        raise StationError(401, "Código de vinculación no válido")
    value = value.replace("-", "").replace(" ", "").upper()
    if len(value) != CODE_SIZE or any(ch not in CODE_ALPHABET for ch in value):
        raise StationError(401, "Código de vinculación no válido")
    return value


def normalize_secret(value: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise StationError(401, "Credencial de instalación no válida")
    return value.lower()


def lock_race(db: Session, race_id: UUID) -> Race:
    race = db.scalar(select(Race).where(Race.id == race_id)
                     .with_for_update().execution_options(populate_existing=True))
    if race is None:
        raise StationError(404, "Carrera inexistente")
    if race.status not in ("pending", "active"):
        raise StationError(409, "La carrera no admite nuevas asignaciones")
    return race


def lock_device(db: Session, device_id: UUID) -> Device:
    device = db.scalar(select(Device).where(Device.id == device_id)
                       .with_for_update().execution_options(populate_existing=True))
    if device is None:
        raise StationError(404, "Dispositivo inexistente")
    return device


def checkpoint_for(db: Session, race_id: UUID, checkpoint_id: UUID,
                   mode: str) -> Checkpoint:
    point = db.scalar(select(Checkpoint).where(
        Checkpoint.race_id == race_id, Checkpoint.id == checkpoint_id,
    ).with_for_update().execution_options(populate_existing=True))
    if point is None:
        raise StationError(404, "Checkpoint ajeno a esta carrera")
    if not point.active:
        raise StationError(409, "Checkpoint inactivo")
    if mode not in MODES or (point.capture_mode != "hybrid" and point.capture_mode != mode):
        raise StationError(409, "Modo de captura incompatible con el checkpoint")
    return point


def active_assignment(db: Session, device_id: UUID) -> DeviceAssignment | None:
    return db.scalar(select(DeviceAssignment).where(
        DeviceAssignment.device_id == device_id,
        DeviceAssignment.ended_at.is_(None),
    ).execution_options(populate_existing=True))


def issue_code(db: Session, race_id: UUID, checkpoint_id: UUID,
               mode: str = "manual", minutes: int = 15):
    if not 1 <= minutes <= 60:
        raise StationError(422, "La vigencia debe ser de 1 a 60 minutos")
    lock_race(db, race_id)
    checkpoint_for(db, race_id, checkpoint_id, mode)
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_SIZE))
    issued = now()
    code = StationPairingCode(
        code_hash=digest(raw),
        race_id=race_id,
        checkpoint_id=checkpoint_id,
        capture_mode=mode,
        issued_at=issued,
        expires_at=issued + timedelta(minutes=minutes),
    )
    db.add(code)
    db.flush()
    return code, "-".join(raw[i:i+5] for i in range(0, CODE_SIZE, 5))


def redeem_code(db: Session, data: StationPairRequest):
    code_hash = digest(normalize_code(data.code.get_secret_value()))
    secret_hash = digest(normalize_secret(data.device_secret.get_secret_value()))

    # Lectura inicial de una columna; después bloqueamos carrera y código,
    # siempre en este orden. Releemos bajo bloqueo para impedir doble consumo.
    race_id = db.scalar(select(StationPairingCode.race_id)
                        .where(StationPairingCode.code_hash == code_hash))
    if race_id is None:
        raise StationError(401, "Código de vinculación no válido")
    lock_race(db, race_id)
    code = db.scalar(select(StationPairingCode).where(
        StationPairingCode.code_hash == code_hash,
    ).with_for_update().execution_options(populate_existing=True))
    if code is None:
        raise StationError(401, "Código de vinculación no válido")
    if code.revoked_at is not None:
        raise StationError(410, "Código revocado")

    # Un código usado permite únicamente repetir la respuesta original con
    # la misma identidad y clave. No crea otra asignación ni otro dispositivo.
    if code.used_at is not None:
        previous = db.get(StationInstallation, data.installation_id, populate_existing=True)
        if (previous is None or previous.device_id != code.device_id
                or previous.revoked_at is not None
                or not hmac.compare_digest(previous.secret_hash, secret_hash)):
            raise StationError(409, "Código ya utilizado por otra instalación")
        device = lock_device(db, previous.device_id)
        previous = db.get(StationInstallation, data.installation_id, populate_existing=True)
        if not device.active or previous.revoked_at is not None:
            raise StationError(403, "Instalación deshabilitada")
        assignment = active_assignment(db, device.id)
        if assignment is None or assignment.id != code.assignment_id:
            raise StationError(409, "La asignación del código ya terminó")
        checkpoint_for(db, race_id, code.checkpoint_id, code.capture_mode)
        device.last_seen_at = now()
        db.flush()
        return device, assignment

    if now() >= code.expires_at:
        raise StationError(410, "Código vencido")
    checkpoint_for(db, race_id, code.checkpoint_id, code.capture_mode)

    existing_id = db.scalar(select(StationInstallation.device_id).where(
        StationInstallation.installation_id == data.installation_id
    ))
    if existing_id is None:
        # PK de instalación y hash únicos impiden registrar en paralelo
        # dos identidades o reutilizar la misma clave en otra instalación.
        if db.scalar(select(StationInstallation.installation_id)
                     .where(StationInstallation.secret_hash == secret_hash)) is not None:
            raise StationError(409, "La clave ya pertenece a otra instalación")
        device = Device(name=data.name, type=data.type, platform=data.platform,
                        app_version=data.app_version)
        db.add(device)
        db.flush()
        installation = StationInstallation(
            installation_id=data.installation_id, device_id=device.id,
            secret_hash=secret_hash, created_at=now(),
        )
        db.add(installation)
        db.flush()
    else:
        device = lock_device(db, existing_id)
        installation = db.get(StationInstallation, data.installation_id,
                              populate_existing=True)
        if not device.active or installation.revoked_at is not None:
            raise StationError(403, "Instalación deshabilitada")
        if not hmac.compare_digest(installation.secret_hash, secret_hash):
            raise StationError(401, "Credencial de instalación no válida")
        if active_assignment(db, device.id) is not None:
            raise StationError(409, "El equipo ya tiene una asignación activa; libérala en la Dell")
        device.platform = data.platform
        device.app_version = data.app_version

    # Volvemos a verificar después de posibles bloqueos.
    assigned = now()
    if assigned >= code.expires_at:
        raise StationError(410, "Código vencido")
    assignment = DeviceAssignment(
        device_id=device.id, race_id=code.race_id, checkpoint_id=code.checkpoint_id,
        capture_mode=code.capture_mode, assigned_at=assigned,
    )
    db.add(assignment)
    db.flush()
    code.used_at = assigned
    code.device_id = device.id
    code.assignment_id = assignment.id
    device.last_seen_at = assigned
    db.flush()
    return device, assignment


def authenticate(db: Session, secret: str) -> Device:
    hashed = digest(normalize_secret(secret))
    installation = db.scalar(select(StationInstallation).where(
        StationInstallation.secret_hash == hashed,
    ))
    if installation is None:
        raise StationError(401, "Credencial no reconocida")
    device = lock_device(db, installation.device_id)
    installation = db.get(StationInstallation, installation.installation_id,
                          populate_existing=True)
    if installation.revoked_at is not None or not device.active:
        raise StationError(403, "Instalación deshabilitada")
    device.last_seen_at = now()
    db.flush()
    return device


def station_config(db: Session, device: Device, assignment: DeviceAssignment | None):
    installation = db.scalar(select(StationInstallation).where(
        StationInstallation.device_id == device.id
    ))
    result = {
        "device_id": str(device.id),
        "installation_id": str(installation.installation_id),
        "device_name": device.name,
        "device_type": device.type,
        "server_time": now().isoformat(),
        "assignment": None,
    }
    if assignment is not None:
        race = db.get(Race, assignment.race_id, populate_existing=True)
        point = db.get(Checkpoint, assignment.checkpoint_id, populate_existing=True)
        result["assignment"] = {
            "assignment_id": str(assignment.id),
            "event_id": str(race.event_id),
            "race_id": str(race.id),
            "race_name": race.name,
            "race_status": race.status,
            "race_distance_m": race.distance_m,
            "started_at": race.started_at.isoformat() if race.started_at else None,
            "finished_at": race.finished_at.isoformat() if race.finished_at else None,
            "checkpoint_id": str(point.id),
            "checkpoint_name": point.name,
            "checkpoint_position": point.position,
            "checkpoint_type": point.type,
            "checkpoint_active": point.active,
            "capture_mode": assignment.capture_mode,
            "assigned_at": assignment.assigned_at.isoformat(),
            "ended_at": assignment.ended_at.isoformat() if assignment.ended_at else None,
            "category_ranges": [
                {"bib_from": interval.bib_from, "bib_to": interval.bib_to,
                 "category_id": str(category.id), "category_name": category.name}
                for interval, category in db.execute(
                    select(CategoryRange, Category).join(
                        Category,
                        (CategoryRange.category_id == Category.id)
                        & (CategoryRange.race_id == Category.race_id),
                    ).where(CategoryRange.race_id == race.id).order_by(CategoryRange.bib_from)
                )
            ],
        }
    return result


def end_assignment(db: Session, assignment_id: UUID) -> DeviceAssignment:
    device_id = db.scalar(select(DeviceAssignment.device_id)
                          .where(DeviceAssignment.id == assignment_id))
    if device_id is None:
        raise StationError(404, "Asignación inexistente")
    lock_device(db, device_id)
    assignment = db.get(DeviceAssignment, assignment_id, populate_existing=True)
    if assignment.ended_at is None:
        instant = now()
        if instant < assignment.assigned_at:
            raise StationError(409, "Reloj del núcleo anterior a la asignación")
        assignment.ended_at = instant
        db.flush()
    return assignment


def revoke_code(db: Session, code_id: UUID):
    race_id = db.scalar(select(StationPairingCode.race_id)
                        .where(StationPairingCode.id == code_id))
    if race_id is None:
        raise StationError(404, "Código inexistente")
    # Bloqueo del código; no se obtiene después un bloqueo de carrera.
    code = db.scalar(select(StationPairingCode).where(StationPairingCode.id == code_id)
                     .with_for_update().execution_options(populate_existing=True))
    if code.used_at is not None:
        raise StationError(409, "Código consumido; libera o revoca el dispositivo")
    if code.revoked_at is None:
        code.revoked_at = now()
        db.flush()
    return code


def revoke_installation(db: Session, device_id: UUID):
    device = lock_device(db, device_id)
    installation = db.scalar(select(StationInstallation)
                             .where(StationInstallation.device_id == device_id)
                             .execution_options(populate_existing=True))
    if installation is None:
        raise StationError(404, "Dispositivo sin instalación vinculada")
    if installation.revoked_at is None:
        assignment = active_assignment(db, device_id)
        if assignment is not None:
            end_assignment(db, assignment.id)
        installation.revoked_at = now()
        device.active = False
        db.flush()
    return installation
