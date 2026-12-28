import pytest

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import get_settings


@pytest.fixture
def db():
    settings = get_settings()
    engine = create_engine(settings.test_database_url)

    try:
        with engine.connect() as connection:
            row = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()

            # Nunca realizamos escrituras en la base principal.
            if row[0] != "run_next_test_db":
                raise RuntimeError("Base de pruebas incorrecta")

            if row[1] != "run_next_test_user":
                raise RuntimeError("Usuario de pruebas incorrecto")

            connection.rollback()

            session = Session(bind=connection)

            try:
                yield session
            finally:
                session.rollback()
                session.close()

    finally:
        engine.dispose()


