from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text

from app.core.config import get_settings
from app.db.base import Base
import app.models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata
settings = get_settings()


# Seleccionamos la base donde trabajara Alembic.
arguments = context.get_x_argument(as_dictionary=True)
environment = arguments.get("env", "development")

if environment == "development":
    database_url = settings.database_url
    expected_database = "run_next_db"
    expected_user = "run_next_user"

elif environment == "test":
    database_url = settings.test_database_url
    expected_database = "run_next_test_db"
    expected_user = "run_next_test_user"

else:
    raise RuntimeError("Entorno de migracion no permitido")


def run_migrations_offline():
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    engine = create_engine(
        database_url,
        poolclass=pool.NullPool,
        connect_args={"connect_timeout": 5},
    )

    try:
        with engine.connect() as connection:

            # Verificamos que estamos en la base correcta.
            row = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()

            if row[0] != expected_database:
                raise RuntimeError("Base de datos incorrecta")

            if row[1] != expected_user:
                raise RuntimeError("Usuario de base de datos incorrecto")

            connection.rollback()

            print(f"BASE VERIFICADA: {row[0]}")
            print(f"USUARIO VERIFICADO: {row[1]}")

            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
