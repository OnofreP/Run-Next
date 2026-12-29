from contextlib import contextmanager

from sqlalchemy import text

from app.db.session import SessionLocal


@contextmanager
def station_db():
    """Únicamente núcleo local, nunca la base de pruebas por accidente."""
    with SessionLocal() as db:
        identity = db.execute(text("SELECT current_database(), current_user")).one()
        if tuple(identity) != ("run_next_db", "run_next_user"):
            raise RuntimeError("Base de estaciones incorrecta")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
