"""Flujo inicial de operaciones con nucleo. Captura de campo para un participante de prueba.

Ejecutar unicamente en una red privada controlada por el organizador.
"""
import argparse
import hashlib
import hmac
import json
import os
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.models import (
    Category, CategoryRange, Checkpoint, Device, DeviceAssignment, Event,
    PassageEvent, Race, Route, RoutePoint, SyncReceipt,
)
from app.services.runner_service import RunnerService

CONFIG = Path(__file__).resolve().parents[1] / ".env.field"
BIB = 1

# No se publica la API administrativa existente en la red de campo.
app = FastAPI(title="Run Next - Prueba de campo", docs_url=None,
              redoc_url=None, openapi_url=None)


def now():
    return datetime.now(timezone.utc)


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PassPayload(Payload):
    message_id: UUID
    checkpoint_id: UUID
    captured_at: AwareDatetime


class Point(Payload):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    altitude_m: float | None = None
    accuracy_m: float | None = Field(default=None, gt=0)
    speed_mps: float | None = Field(default=None, ge=0)
    recorded_at: AwareDatetime


class Marker(Point):
    distance_m: float = Field(ge=0)


class RoutePayload(Payload):
    message_id: UUID
    name: str = Field(min_length=1, max_length=150)
    distance_m: float = Field(ge=0)
    duration_ms: int = Field(ge=0)
    started_at: AwareDatetime
    finished_at: AwareDatetime
    points: list[Point] = Field(min_length=2, max_length=30000)
    markers: list[Marker] = Field(min_length=3, max_length=5)


@contextmanager
def field_db():
    with SessionLocal() as db:
        identity = db.execute(text(
            "SELECT current_database(), current_user"
        )).one()
        if tuple(identity) != ("run_next_db", "run_next_user"):
            raise RuntimeError("Base de campo incorrecta")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise


def create_field(db):
    event = Event(name=f"PRUEBA DE CAMPO {now().isoformat(timespec='seconds')}",
                  status="draft", description="Participante virtual. No oficial.")
    db.add(event)
    db.flush()
    # Distancia provisional, sustituida por el recorrido medido.
    race = Race(event_id=event.id, name="Recorrido a pie",
                distance_m=1, status="pending")
    db.add(race)
    db.flush()
    category = Category(race_id=race.id, name="Prueba")
    db.add(category)
    db.flush()
    db.add(CategoryRange(race_id=race.id, category_id=category.id,
                         bib_from=BIB, bib_to=BIB))
    config = {"race_id": str(race.id), "devices": {}}
    for role, kind in [("telefono", "mobile"), ("tablet", "tablet")]:
        device = Device(name=f"Campo - {role}", type=kind, platform="android")
        db.add(device)
        db.flush()
        config["devices"][role] = {
            "id": str(device.id), "token": secrets.token_urlsafe(24)
        }
    db.flush()
    return config


def load_config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        raise HTTPException(503, "Prueba no preparada") from None


def auth(authorization: str = Header(default="")):
    config = load_config()
    for role, device in config["devices"].items():
        if hmac.compare_digest(authorization.encode(), ("Bearer " + device["token"]).encode()):
            return (UUID(config["race_id"]), UUID(device["id"]), role)
    raise HTTPException(401, "Codigo de vinculacion incorrecto")


def checkpoints(db, race_id):
    return list(db.scalars(select(Checkpoint).where(
        Checkpoint.race_id == race_id
    ).order_by(Checkpoint.position)))


def lock_race(db, race_id, device_id):
    race = db.scalar(select(Race).where(Race.id == race_id).with_for_update())
    device = db.get(Device, device_id)
    if race is None or device is None or not device.active:
        raise HTTPException(403, "Sesion de campo no disponible")
    return race


def fingerprint(payload):
    data = json.dumps(payload.model_dump(mode="json"), sort_keys=True,
                      separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode("utf8")).hexdigest()


def prior_receipt(db, device_id, payload, kind):
    existing = db.scalar(select(SyncReceipt).where(
        SyncReceipt.device_id == device_id,
        SyncReceipt.message_id == payload.message_id,
    ))
    if existing is not None:
        if existing.payload_hash != fingerprint(payload) or existing.message_type != kind:
            raise HTTPException(409, "UUID reutilizado con contenido diferente")
    return existing


def confirmed(db, device_id, payload, kind):
    receipt = SyncReceipt(
        device_id=device_id, message_id=payload.message_id,
        message_type=kind, transport="direct", payload_hash=fingerprint(payload),
        passage_id=payload.message_id if kind == "passage" else None,
        route_id=payload.message_id if kind == "route" else None,
    )
    db.add(receipt)
    db.flush()
    return receipt


def receipt_response(receipt):
    return {"status": "CORE_CONFIRMED", "message_id": str(receipt.message_id),
            "receipt_id": str(receipt.id), "confirmed_at": receipt.confirmed_at.isoformat()}


def start_race(db, race_id):
    race = db.scalar(select(Race).where(Race.id == race_id).with_for_update())
    if race is None or race.route_id is None or race.status != "pending":
        raise HTTPException(409, "Primero sincroniza la ruta; la carrera debe estar pendiente")
    if len(checkpoints(db, race_id)) < 3:
        raise HTTPException(409, "No hay suficientes checkpoints")
    race.started_at = now()
    race.status = "active"
    db.get(Event, race.event_id).status = "active"
    db.flush()
    return race


def finish_race(db, race_id):
    race = db.scalar(select(Race).where(Race.id == race_id).with_for_update())
    if race is None or race.status != "active":
        raise HTTPException(409, "La carrera no esta activa")
    captured = set(db.scalars(select(PassageEvent.checkpoint_id).where(
        PassageEvent.race_id == race_id
    )))
    missing = [cp.name for cp in checkpoints(db, race_id) if cp.id not in captured]
    if missing:
        raise HTTPException(409, "Faltan pasos: " + ", ".join(missing))
    finished_at = now()
    last = db.scalar(select(PassageEvent.captured_at).where(
        PassageEvent.race_id == race_id
    ).order_by(PassageEvent.captured_at.desc()).limit(1))
    if last is not None and last > finished_at:
        raise HTTPException(409, "Espera a que el reloj alcance el ultimo paso observado")
    race.finished_at = finished_at
    race.status = "finished"
    db.get(Event, race.event_id).status = "finished"
    db.flush()
    return race


def record_pass(db, race_id, device_id, payload):
    race = lock_race(db, race_id, device_id)
    existing = prior_receipt(db, device_id, payload, "passage")
    if existing:
        return existing
    if db.get(PassageEvent, payload.message_id) is not None:
        raise HTTPException(409, "UUID ya utilizado")
    if race.route_id is None or race.status not in ("active", "finished"):
        raise HTTPException(409, "Descarga una carrera iniciada por el nucleo")
    point = db.get(Checkpoint, payload.checkpoint_id)
    if point is None or point.race_id != race_id or not point.active:
        raise HTTPException(422, "El checkpoint no pertenece a esta carrera")
    capture = payload.captured_at
    if capture < race.started_at or capture > now() + timedelta(seconds=20):
        raise HTTPException(422, "Hora fuera de la carrera. Revisa el reloj del dispositivo")
    if race.finished_at is not None and capture > race.finished_at:
        raise HTTPException(422, "Paso posterior al cierre de la carrera")
    same_device = db.scalar(select(PassageEvent.id).where(
        PassageEvent.race_id == race_id,
        PassageEvent.checkpoint_id == point.id,
        PassageEvent.device_id == device_id,
        PassageEvent.bib == BIB,
    ).limit(1))
    if same_device is not None:
        raise HTTPException(409, "Este dispositivo ya registro este punto con otro UUID")
    # Los dos dispositivos pueden capturar puntos distintos o el mismo.
    # Los tiempos de llegada al servidor no establecen el orden de la carrera.
    runner = RunnerService.get_or_create(db, race_id, BIB)
    assignment = DeviceAssignment(
        device_id=device_id, race_id=race_id, checkpoint_id=point.id,
        capture_mode="manual", assigned_at=capture, ended_at=capture,
    )
    db.add(assignment)
    db.flush()
    db.add(PassageEvent(
        id=payload.message_id, race_id=race_id, runner_id=runner.id,
        checkpoint_id=point.id, device_id=device_id, assignment_id=assignment.id,
        source="manual", bib=BIB, captured_at=capture,
    ))
    db.flush()
    return confirmed(db, device_id, payload, "passage")


def record_route(db, race_id, device_id, payload):
    race = lock_race(db, race_id, device_id)
    existing = prior_receipt(db, device_id, payload, "route")
    if existing:
        return existing
    if race.route_id is not None or db.get(Route, payload.message_id) is not None:
        raise HTTPException(409, "Ya existe un recorrido para esta prueba o UUID")
    if race.status != "pending":
        raise HTTPException(409, "No se puede modificar la ruta de una carrera iniciada")
    if not payload.name.strip() or payload.finished_at < payload.started_at:
        raise HTTPException(422, "Recorrido invalido")
    if payload.started_at < race.created_at - timedelta(seconds=30):
        raise HTTPException(422, "El recorrido es anterior a la prueba")
    if payload.finished_at > now() + timedelta(seconds=20):
        raise HTTPException(422, "Reloj del telefono incorrecto")
    if payload.distance_m <= 0:
        raise HTTPException(422, "El recorrido no tiene distancia")
    if any(a.recorded_at >= b.recorded_at for a, b in zip(payload.points, payload.points[1:])):
        raise HTTPException(422, "Puntos GPS fuera de orden")
    if any(a.recorded_at > b.recorded_at or a.distance_m > b.distance_m
           for a, b in zip(payload.markers, payload.markers[1:])):
        raise HTTPException(422, "Marcas GPS fuera de orden")
    if any(m.distance_m > payload.distance_m + 1 for m in payload.markers):
        raise HTTPException(422, "Marca GPS fuera de la distancia")
    route = Route(id=payload.message_id, name=payload.name.strip(),
                  distance_m=payload.distance_m, duration_ms=payload.duration_ms,
                  point_count=len(payload.points), source="mobile",
                  started_at=payload.started_at, finished_at=payload.finished_at)
    db.add(route)
    db.flush()
    db.add_all([
        RoutePoint(route_id=route.id, sequence=i, **point.model_dump())
        for i, point in enumerate(payload.points)
    ])
    for i, marker in enumerate(payload.markers):
        kind = "start" if i == 0 else "finish" if i == len(payload.markers) - 1 else "intermediate"
        name = "Salida" if kind == "start" else "Meta" if kind == "finish" else f"Checkpoint {i}"
        db.add(Checkpoint(
            race_id=race_id, name=name, position=i, type=kind,
            latitude=marker.latitude, longitude=marker.longitude,
            distance_m=0 if i == 0 else marker.distance_m,
            capture_mode="manual", required=True,
        ))
    race.route_id = route.id
    race.distance_m = max(1, round(route.distance_m))
    db.flush()
    return confirmed(db, device_id, payload, "route")


@app.get("/field/pair")
def pair(context=Depends(auth)):
    race_id, device_id, role = context
    with field_db() as db:
        race = lock_race(db, race_id, device_id)
        return {"race_id": str(race_id), "device_id": str(device_id),
                "role": role, "bib": BIB, "created_at": race.created_at.isoformat(),
                "server_time": now().isoformat(),
                "route_id": str(race.route_id) if race.route_id else None,
                "race_status": race.status,
                "started_at": race.started_at.isoformat() if race.started_at else None,
                "checkpoints": [{"id": str(cp.id), "name": cp.name,
                                 "position": cp.position, "latitude": cp.latitude,
                                 "longitude": cp.longitude, "distance_m": cp.distance_m}
                                for cp in checkpoints(db, race_id)]}


@app.post("/field/pass")
def passage(payload: PassPayload, context=Depends(auth)):
    race_id, device_id, _ = context
    try:
        with field_db() as db:
            result = receipt_response(record_pass(db, race_id, device_id, payload))
        return result
    except IntegrityError:
        raise HTTPException(409, "Conflicto de integridad; registro no confirmado") from None


@app.post("/field/route")
def route_upload(payload: RoutePayload, context=Depends(auth)):
    race_id, device_id, _ = context
    try:
        with field_db() as db:
            result = receipt_response(record_route(db, race_id, device_id, payload))
        return result
    except IntegrityError:
        raise HTTPException(409, "Conflicto de integridad; recorrido no confirmado") from None


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "start", "finish", "status"])
    args = parser.parse_args()
    if args.action == "prepare":
        if CONFIG.exists():
            parser.error("Ya existe una prueba configurada; usa status.")
        # El fichero es privado e ignorado por Git.
        fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w") as file:
                with field_db() as db:
                    config = create_field(db)
                    json.dump(config, file, indent=2)
        except BaseException:
            CONFIG.unlink(missing_ok=True)
            raise
        print("PRUEBA CREADA. No compartas estos codigos fuera de tus dispositivos:")
        for role, device in config["devices"].items():
            print(f"{role.upper()}: {device['token']}")
    else:
        config = load_config()
        race_id = UUID(config["race_id"])
        with field_db() as db:
            if args.action in ("start", "finish"):
                try:
                    race = start_race(db, race_id) if args.action == "start" else finish_race(db, race_id)
                except HTTPException as exc:
                    parser.exit(1, f"ERROR: {exc.detail}\n")
                print(f"CARRERA: {race.status} | {race.started_at.isoformat()}")
                return
            race = db.get(Race, race_id)
            print(f"PRUEBA: {race.id} | {race.status} | Participante virtual {BIB}")
            route = db.get(Route, race.route_id) if race.route_id else None
            if route:
                print(f"GPS: {route.distance_m:.1f} m | {route.point_count} coordenadas")
            else:
                print("GPS: pendiente")
            device_names = {UUID(d["id"]): role for role, d in config["devices"].items()}
            unique = 0
            total = 0
            points = checkpoints(db, race_id)
            for cp in points:
                rows = list(db.scalars(select(PassageEvent).where(
                    PassageEvent.race_id == race_id, PassageEvent.checkpoint_id == cp.id
                ).order_by(PassageEvent.captured_at)))
                print(f"{cp.name} ({cp.latitude}, {cp.longitude}): {len(rows)} observaciones")
                if rows:
                    unique += 1
                    total += len(rows)
                    # Un paso logico; conservamos todas las evidencias originales.
                    elapsed = (rows[0].captured_at - race.started_at).total_seconds()
                    print(f"  Primer paso observado: {elapsed:.2f}s (provisional)")
                for row in rows:
                    delay = (row.received_at - row.captured_at).total_seconds()
                    print(f"  {device_names.get(row.device_id, 'otro')}: "
                          f"{row.captured_at.isoformat()} | recibido {delay:.1f}s despues")
            count = db.scalar(text("SELECT count(*) FROM sync_receipts WHERE device_id IN "
                                   "(SELECT id FROM devices WHERE id = :a OR id = :b)"),
                              {"a": UUID(config["devices"]["telefono"]["id"]),
                               "b": UUID(config["devices"]["tablet"]["id"])})
            print(f"PUNTOS OBSERVADOS: {unique}/{len(points)} | REGISTROS BRUTOS: {total}")
            print(f"CONFIRMACIONES: {count}")


if __name__ == "__main__":
    cli()
