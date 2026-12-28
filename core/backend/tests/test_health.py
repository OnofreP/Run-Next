import asyncio

import httpx

from app.main import app


# Realizamos solicitudes internas sin levantar el servidor.
def request(path):

    async def execute():
        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.get(path)

    return asyncio.run(execute())


def test_root():
    response = request("/")

    assert response.status_code == 200
    assert response.json()["app"] == "Run Next Core"


def test_health():
    response = request("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["mode"] == "local"


def test_database_health():
    response = request("/api/health/database")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "run_next_db"
