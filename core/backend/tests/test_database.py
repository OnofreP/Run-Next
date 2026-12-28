import pytest

from sqlalchemy import create_engine, text

from app.core.config import get_settings


settings = get_settings()


@pytest.mark.parametrize(
    "url,database,user,other_database",
    [
        (
            settings.database_url,
            "run_next_db",
            "run_next_user",
            "run_next_test_db",
        ),
        (
            settings.test_database_url,
            "run_next_test_db",
            "run_next_test_user",
            "run_next_db",
        ),
    ],
    ids=["principal", "pruebas"],
)
def test_database_isolation(
    url,
    database,
    user,
    other_database,
):
    engine = create_engine(url)

    try:
        with engine.connect() as connection:
            row = connection.execute(
                text("""
                    SELECT
                        current_database(),
                        current_user,
                        has_database_privilege(
                            current_user,
                            :other_database,
                            'CONNECT'
                        )
                """),
                {"other_database": other_database},
            ).one()

            assert row[0] == database
            assert row[1] == user
            assert row[2] is False

    finally:
        engine.dispose()
