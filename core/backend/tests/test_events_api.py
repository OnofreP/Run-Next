import asyncio
from uuid import uuid4

import httpx
import pytest

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.models import Event


# Cliente de pruebas conectado exclusivamente
# a la base de datos de pruebas.
class ApiClient:

    def request(self, method, path, **kwargs):

        async def execute():
            transport = httpx.ASGITransport(
                app=app
            )

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://test",
            ) as client:
                return await client.request(
                    method,
                    path,
                    **kwargs,
                )

        return asyncio.run(execute())

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def patch(self, path, **kwargs):
        return self.request("PATCH", path, **kwargs)


@pytest.fixture
def api():
    engine = create_engine(
        get_settings().test_database_url
    )

    try:
        with engine.connect() as connection:
            row = connection.execute(text("""
                SELECT
                    current_database(),
                    current_user
            """)).one()

            assert row[0] == "run_next_test_db"
            assert row[1] == "run_next_test_user"

            connection.rollback()

            transaction = connection.begin()

            session = Session(
                bind=connection,
                join_transaction_mode="create_savepoint",
                expire_on_commit=False,
            )

            def override_db():
                yield session

            previous_overrides = (
                app.dependency_overrides.copy()
            )

            app.dependency_overrides[get_db] = (
                override_db
            )

            try:
                yield ApiClient(), session

            finally:
                app.dependency_overrides.clear()
                app.dependency_overrides.update(
                    previous_overrides
                )

                session.close()

                assert transaction.is_active, (
                    "La transaccion externa fue cerrada"
                )

                transaction.rollback()

    finally:
        engine.dispose()


BASE = "/api/v1/events"


def create_event(client, **changes):
    payload = {
        "name": "Carrera Run Next",
        "description": "Evento deportivo de pruebas",
        "location": "Villa Guerrero",
        "timezone": "America/Mexico_City",
        "scheduled_at": "2027-02-15T08:00:00-06:00",
    }

    payload.update(changes)

    response = client.post(
        BASE,
        json=payload,
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_create_event(api):
    client, session = api

    event = create_event(client)

    assert event["id"]
    assert event["name"] == "Carrera Run Next"
    assert event["status"] == "draft"
    assert event["created_at"]
    assert event["updated_at"]

    stored = session.get(
        Event,
        __import__("uuid").UUID(event["id"]),
    )

    assert stored is not None
    assert stored.name == event["name"]


def test_create_minimal_event(api):
    client, _ = api

    response = client.post(
        BASE,
        json={"name": "Evento minimo"},
    )

    assert response.status_code == 201

    event = response.json()

    assert event["status"] == "draft"
    assert event["timezone"] == "America/Mexico_City"
    assert event["description"] is None
    assert event["location"] is None
    assert event["scheduled_at"] is None


def test_trim_event_name(api):
    client, _ = api

    event = create_event(
        client,
        name="  Carrera de montana  ",
    )

    assert event["name"] == "Carrera de montana"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": None},
        {"name": "a" * 151},
        {"name": "Carrera", "timezone": "Incorrecta"},
        {"name": "Carrera", "timezone": None},
        {"name": "Carrera", "location": "a" * 251},
        {"name": "Carrera", "description": "a" * 5001},
        {"name": "Carrera", "status": "active"},
        {"name": "Carrera", "id": str(uuid4())},
        {
            "name": "Carrera",
            "scheduled_at": "2027-02-15T08:00:00",
        },
        {
            "name": "Carrera",
            "scheduled_at": "fecha incorrecta",
        },
    ],
)
def test_invalid_event_creation(api, payload):
    client, _ = api

    response = client.post(
        BASE,
        json=payload,
    )

    assert response.status_code == 422


def test_empty_event_list(api):
    client, _ = api

    response = client.get(BASE)

    assert response.status_code == 200

    assert response.json() == {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0,
    }


def test_get_event(api):
    client, _ = api

    event = create_event(client)

    response = client.get(
        f"{BASE}/{event['id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == event["id"]


def test_event_not_found(api):
    client, _ = api

    response = client.get(
        f"{BASE}/{uuid4()}"
    )

    assert response.status_code == 404


def test_invalid_event_uuid(api):
    client, _ = api

    response = client.get(
        f"{BASE}/incorrecto"
    )

    assert response.status_code == 422


def test_list_multiple_events(api):
    client, _ = api

    for number in range(3):
        create_event(
            client,
            name=f"Evento {number}",
        )

    response = client.get(BASE)

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert len(data["items"]) == 3


def test_event_pagination(api):
    client, _ = api

    for number in range(5):
        create_event(
            client,
            name=f"Evento {number}",
        )

    first = client.get(
        BASE,
        params={"limit": 2, "offset": 0},
    ).json()

    second = client.get(
        BASE,
        params={"limit": 2, "offset": 2},
    ).json()

    third = client.get(
        BASE,
        params={"limit": 2, "offset": 4},
    ).json()

    assert first["total"] == 5
    assert second["total"] == 5
    assert third["total"] == 5

    assert len(first["items"]) == 2
    assert len(second["items"]) == 2
    assert len(third["items"]) == 1

    ids = [
        item["id"]
        for page in (first, second, third)
        for item in page["items"]
    ]

    assert len(set(ids)) == 5


def test_filter_events_by_status(api):
    client, session = api

    create_event(client, name="Borrador")

    session.add(
        Event(
            name="Evento programado",
            status="scheduled",
        )
    )

    session.commit()

    response = client.get(
        BASE,
        params={"status": "scheduled"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["status"] == "scheduled"


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": -1},
        {"offset": -1},
        {"status": "incorrecto"},
    ],
)
def test_invalid_list_parameters(api, params):
    client, _ = api

    response = client.get(
        BASE,
        params=params,
    )

    assert response.status_code == 422


def test_update_event(api):
    client, _ = api

    event = create_event(client)

    response = client.patch(
        f"{BASE}/{event['id']}",
        json={
            "name": "Run Next Trail 2027",
            "location": "Malinalco",
        },
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["id"] == event["id"]
    assert updated["name"] == "Run Next Trail 2027"
    assert updated["location"] == "Malinalco"
    assert updated["status"] == "draft"

    stored = client.get(
        f"{BASE}/{event['id']}"
    ).json()

    assert stored["name"] == updated["name"]


def test_partial_update(api):
    client, _ = api

    event = create_event(client)

    response = client.patch(
        f"{BASE}/{event['id']}",
        json={"name": "Nuevo nombre"},
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["name"] == "Nuevo nombre"
    assert updated["location"] == event["location"]
    assert updated["description"] == event["description"]
    assert updated["timezone"] == event["timezone"]


def test_clear_optional_fields(api):
    client, _ = api

    event = create_event(client)

    response = client.patch(
        f"{BASE}/{event['id']}",
        json={
            "description": None,
            "location": None,
            "scheduled_at": None,
        },
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["description"] is None
    assert updated["location"] is None
    assert updated["scheduled_at"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": None},
        {"name": ""},
        {"name": "   "},
        {"timezone": None},
        {"timezone": "Incorrecta"},
        {"status": "active"},
        {"id": str(uuid4())},
        {"scheduled_at": "2027-02-15T08:00:00"},
    ],
)
def test_invalid_event_update(api, payload):
    client, _ = api

    event = create_event(client)

    response = client.patch(
        f"{BASE}/{event['id']}",
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "status",
    ["active", "finished", "cancelled"],
)
def test_protected_event_states(api, status):
    client, session = api

    event = Event(
        name="Evento protegido",
        status=status,
    )

    session.add(event)
    session.commit()

    response = client.patch(
        f"{BASE}/{event.id}",
        json={"name": "Modificar evento"},
    )

    assert response.status_code == 409

    stored = client.get(
        f"{BASE}/{event.id}"
    ).json()

    assert stored["name"] == "Evento protegido"
    assert stored["status"] == status


def test_update_scheduled_event(api):
    client, session = api

    event = Event(
        name="Evento programado",
        status="scheduled",
    )

    session.add(event)
    session.commit()

    response = client.patch(
        f"{BASE}/{event.id}",
        json={"name": "Evento actualizado"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "scheduled"


def test_update_nonexistent_event(api):
    client, _ = api

    response = client.patch(
        f"{BASE}/{uuid4()}",
        json={"name": "Evento inexistente"},
    )

    assert response.status_code == 404


def test_delete_event_not_allowed(api):
    client, _ = api

    event = create_event(client)

    response = client.request(
        "DELETE",
        f"{BASE}/{event['id']}",
    )

    assert response.status_code == 405
