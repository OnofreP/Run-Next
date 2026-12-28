from uuid import uuid4

import pytest

from test_events_api import api, create_event
from app.models import Event


def setup_race(client, **changes):
    event = create_event(client)

    path = f"/api/v1/events/{event['id']}/races"

    payload = {
        "name": "10K",
        "distance_m": 10000,
    }

    payload.update(changes)

    response = client.post(path, json=payload)

    assert response.status_code == 201, response.text

    return event, response.json()


def test_race_complete_flow(api):
    client, _ = api

    event, race = setup_race(client)

    assert race["status"] == "pending"
    assert race["event_id"] == event["id"]
    assert race["distance_m"] == 10000

    path = f"/api/v1/races/{race['id']}"

    response = client.get(path)
    assert response.status_code == 200

    response = client.patch(
        path,
        json={"name": "5K", "distance_m": 5000},
    )

    assert response.status_code == 200
    assert response.json()["distance_m"] == 5000

    response = client.get(
        f"/api/v1/events/{event['id']}/races"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_multiple_races(api):
    client, _ = api

    event, race = setup_race(client)

    path = f"/api/v1/events/{event['id']}/races"

    for name, distance in [
        ("5K", 5000),
        ("21K", 21000),
    ]:
        response = client.post(
            path,
            json={
                "name": name,
                "distance_m": distance,
            },
        )

        assert response.status_code == 201

    response = client.get(path)
    assert response.json()["total"] == 3

    response = client.get(
        path,
        params={"limit": 2},
    )

    assert len(response.json()["items"]) == 2


def test_duplicate_race(api):
    client, _ = api

    event, _ = setup_race(client)

    response = client.post(
        f"/api/v1/events/{event['id']}/races",
        json={
            "name": " 10k ",
            "distance_m": 10000,
        },
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "distance",
    [0, -1, True, 5.5, "10000", 2147483648],
)
def test_invalid_distance(api, distance):
    client, _ = api

    event = create_event(client)

    response = client.post(
        f"/api/v1/events/{event['id']}/races",
        json={
            "name": "10K",
            "distance_m": distance,
        },
    )

    assert response.status_code == 422


def test_nonexistent_event(api):
    client, _ = api

    response = client.post(
        f"/api/v1/events/{uuid4()}/races",
        json={
            "name": "10K",
            "distance_m": 10000,
        },
    )

    assert response.status_code == 404


def test_nonexistent_route(api):
    client, _ = api

    event = create_event(client)

    response = client.post(
        f"/api/v1/events/{event['id']}/races",
        json={
            "name": "10K",
            "distance_m": 10000,
            "route_id": str(uuid4()),
        },
    )

    assert response.status_code == 404


def test_event_isolation(api):
    client, _ = api

    first, _ = setup_race(client)
    second = create_event(client)

    response = client.get(
        f"/api/v1/events/{second['id']}/races"
    )

    assert response.json()["total"] == 0

    response = client.get(
        f"/api/v1/events/{first['id']}/races"
    )

    assert response.json()["total"] == 1


@pytest.mark.parametrize(
    "status",
    ["active", "finished", "cancelled"],
)
def test_protected_event(api, status):
    client, session = api

    event = Event(
        name="Evento protegido",
        status=status,
    )

    session.add(event)
    session.commit()

    response = client.post(
        f"/api/v1/events/{event.id}/races",
        json={
            "name": "10K",
            "distance_m": 10000,
        },
    )

    assert response.status_code == 409


def test_nonexistent_race(api):
    client, _ = api

    response = client.get(
        f"/api/v1/races/{uuid4()}"
    )

    assert response.status_code == 404


def test_protected_fields(api):
    client, _ = api

    _, race = setup_race(client)

    response = client.patch(
        f"/api/v1/races/{race['id']}",
        json={"status": "active"},
    )

    assert response.status_code == 422
