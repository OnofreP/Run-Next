"""Salida masiva y cierre administrativo con hora del núcleo."""

from uuid import uuid4

from sqlalchemy import select

from app.models import Category, CategoryRange, Checkpoint, Event, Race
from app.services.station_service import StationError, now


def start_race(db, race_id):
    race = db.scalar(select(Race).where(Race.id == race_id)
                     .with_for_update().execution_options(populate_existing=True))
    if race is None or race.status != "pending":
        raise StationError(409, "Se requiere una carrera pendiente")
    if race.route_id is None:
        raise StationError(409, "Asigna primero el recorrido oficial")
    points = list(db.scalars(select(Checkpoint).where(
        Checkpoint.race_id == race.id, Checkpoint.active.is_(True)
    )))
    if not {"start", "finish"}.issubset({p.type for p in points}):
        raise StationError(409, "Falta salida o meta activa")
    event = db.scalar(select(Event).where(Event.id == race.event_id).with_for_update())
    if event.status not in ("draft", "scheduled", "active"):
        raise StationError(409, "Evento no disponible")
    race.started_at = now()
    race.status = "active"
    event.status = "active"
    db.flush()
    return race


def close_race(db, race_id):
    race = db.scalar(select(Race).where(Race.id == race_id)
                     .with_for_update().execution_options(populate_existing=True))
    if race is None or race.status != "active":
        raise StationError(409, "Se requiere una carrera activa")
    instant = now()
    if instant < race.started_at:
        raise StationError(409, "Revisa el reloj del núcleo")
    race.finished_at = instant
    race.status = "finished"
    # El evento completo puede tener otras carreras. No se cierra aquí.
    db.flush()
    return race



def clone_test_race(db, source_id):
    """Una carrera virtual nueva; comparte únicamente el recorrido ya guardado."""
    source = db.get(Race, source_id)
    if source is None or source.status != "finished" or source.route_id is None:
        raise StationError(409, "Se requiere una carrera finalizada con recorrido")
    points = list(db.scalars(select(Checkpoint).where(
        Checkpoint.race_id == source.id, Checkpoint.active.is_(True)
    ).order_by(Checkpoint.position)))
    if not {"start", "finish"}.issubset({p.type for p in points}):
        raise StationError(409, "El recorrido requiere salida y meta activas")
    event = Event(name=f"PRUEBA ESTACIONES {uuid4().hex[:8]}",
                  description="Participantes virtuales; no son resultados oficiales.",
                  status="draft")
    db.add(event)
    db.flush()
    race = Race(event_id=event.id, name="Prueba manual offline",
                route_id=source.route_id, distance_m=source.distance_m,
                status="pending")
    db.add(race)
    db.flush()
    for point in points:
        db.add(Checkpoint(
            race_id=race.id, name=point.name, position=point.position,
            type=point.type, latitude=point.latitude, longitude=point.longitude,
            distance_m=point.distance_m, required=point.required,
            capture_mode="manual", active=True,
        ))
    for name, lower, upper in (("Prueba A", 1, 50), ("Prueba B", 51, 100)):
        category = Category(race_id=race.id, name=name)
        db.add(category)
        db.flush()
        db.add(CategoryRange(race_id=race.id, category_id=category.id,
                             bib_from=lower, bib_to=upper))
    db.flush()
    return race
