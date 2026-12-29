"""Administración local de estaciones desde la Dell; no expone HTTP."""

import argparse
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.db.station_session import station_db
from app.services.race_clock_service import start_race, close_race, clone_test_race
from app.models import Checkpoint, Device, PassageEvent, Race, StationInstallation, StationPairingCode, SyncReceipt
from app.services.station_service import (
    StationError, active_assignment, end_assignment, issue_code,
    revoke_code, revoke_installation,
)


def run(args):
    lines = []
    with station_db() as db:
        if args.command == "races":
            for race in db.scalars(select(Race).order_by(Race.created_at.desc())):
                lines.append(f"{race.id} | {race.status} | {race.name}")

        elif args.command == "checkpoints":
            for point in db.scalars(select(Checkpoint).where(
                Checkpoint.race_id == args.race,
            ).order_by(Checkpoint.position)):
                lines.append(f"{point.id} | {point.position} | {point.name} | "
                             f"{point.capture_mode} | {'activo' if point.active else 'inactivo'}")

        elif args.command == "clone-test":
            race = clone_test_race(db, args.source_race)
            lines.append(f"NUEVA PRUEBA: {race.id} | {race.status}")
            for point in db.scalars(select(Checkpoint).where(
                Checkpoint.race_id == race.id
            ).order_by(Checkpoint.position)):
                lines.append(f"{point.id} | {point.name}")
            lines.append("Dorsales virtuales: 1-50 Prueba A, 51-100 Prueba B")

        elif args.command == "status":
            race = db.get(Race, args.race)
            if race is None:
                raise StationError(404, "Carrera inexistente")
            lines.append(f"{race.id} | {race.status} | {race.name}")
            lines.append(f"Salida oficial: {race.started_at}")
            total = 0
            for point in db.scalars(select(Checkpoint).where(
                    Checkpoint.race_id == race.id).order_by(Checkpoint.position)):
                count = db.scalar(select(func.count()).select_from(PassageEvent).where(
                    PassageEvent.race_id == race.id, PassageEvent.checkpoint_id == point.id))
                total += count
                lines.append(f"{point.name}: {count} observaciones")
                for device_name, observations in db.execute(
                    select(Device.name, func.count(PassageEvent.id))
                    .join(PassageEvent, PassageEvent.device_id == Device.id)
                    .where(PassageEvent.race_id == race.id,
                           PassageEvent.checkpoint_id == point.id)
                    .group_by(Device.id, Device.name).order_by(Device.name)
                ):
                    lines.append(f"  {device_name}: {observations}")
            receipts = db.scalar(select(func.count()).select_from(SyncReceipt)
                .join(PassageEvent, SyncReceipt.passage_id == PassageEvent.id)
                .where(PassageEvent.race_id == race.id))
            lines.append(f"REGISTROS BRUTOS: {total} | CONFIRMACIONES DE PASO: {receipts}")
            lines.append("Observaciones sin consolidar; no son clasificaciones oficiales.")

        elif args.command == "issue":
            code, raw = issue_code(db, args.race, args.checkpoint, args.mode, args.minutes)
            point = db.get(Checkpoint, args.checkpoint)
            lines.extend((
                f"CHECKPOINT: {point.name}",
                f"INVITACIÓN: {code.id}",
                f"VENCE: {code.expires_at.astimezone().isoformat()}",
                f"CÓDIGO (privado, solo se muestra una vez): {raw}",
            ))

        elif args.command == "devices":
            for installation in db.scalars(select(StationInstallation)
                                           .order_by(StationInstallation.created_at)):
                device = db.get(Device, installation.device_id)
                assignment = active_assignment(db, device.id)
                lines.append(f"{device.id} | {device.name} | {device.type} | "
                             f"{'activo' if device.active and not installation.revoked_at else 'revocado'}")
                if assignment:
                    point = db.get(Checkpoint, assignment.checkpoint_id)
                    lines.append(f"  Asignación {assignment.id} | {point.name} | Carrera {assignment.race_id}")
                else:
                    lines.append("  Sin asignación activa")

        elif args.command == "codes":
            for code in db.scalars(select(StationPairingCode).where(
                StationPairingCode.race_id == args.race
            ).order_by(StationPairingCode.issued_at.desc())):
                lines.append(f"{code.id} | checkpoint {code.checkpoint_id} | "
                             f"vence {code.expires_at.isoformat()} | usado {bool(code.used_at)} | "
                             f"revocado {bool(code.revoked_at)}")

        elif args.command in ("start-race", "close-race"):
            operation = start_race if args.command == "start-race" else close_race
            race = operation(db, args.race)
            lines.append(f"Carrera {race.id} | {race.status} | salida {race.started_at.isoformat()}")
            if race.finished_at:
                lines.append(f"Cierre administrativo: {race.finished_at.isoformat()}")
        elif args.command == "end":
            assignment = end_assignment(db, args.assignment)
            lines.append(f"Asignación finalizada: {assignment.id} | {assignment.ended_at.isoformat()}")

        elif args.command == "revoke-code":
            code = revoke_code(db, args.invitation)
            lines.append(f"Invitación revocada: {code.id}")

        elif args.command == "revoke-device":
            installation = revoke_installation(db, args.device)
            lines.append(f"Instalación revocada: {installation.device_id}")

    for line in lines:
        print(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("races")
    commands.add_parser("devices")
    for name in ("checkpoints", "codes", "status"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--race", type=UUID, required=True)
    cmd = commands.add_parser("clone-test")
    cmd.add_argument("--source-race", type=UUID, required=True)
    cmd.add_argument("--confirm", action="store_true", required=True)
    cmd = commands.add_parser("issue")
    cmd.add_argument("--race", type=UUID, required=True)
    cmd.add_argument("--checkpoint", type=UUID, required=True)
    cmd.add_argument("--mode", choices=("manual", "camera", "hybrid"), default="manual")
    cmd.add_argument("--minutes", type=int, default=15, choices=range(1, 61), metavar="1-60")
    for name, arg in (("end", "assignment"), ("revoke-code", "invitation"),
                      ("revoke-device", "device")):
        cmd = commands.add_parser(name)
        cmd.add_argument("--" + arg, type=UUID, required=True)
        cmd.add_argument("--confirm", action="store_true", required=True,
                         help="Confirma la operación desde el núcleo local")
    for name in ("start-race", "close-race"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--race", type=UUID, required=True)
        cmd.add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args()

    try:
        run(args)
    except StationError as error:
        parser.exit(1, f"ERROR {error.status_code}: {error.detail}\n")
    except (SQLAlchemyError, RuntimeError):
        parser.exit(1, "ERROR: conflicto o base de datos no disponible; no se emitió ningún código\n")


if __name__ == "__main__":
    main()
