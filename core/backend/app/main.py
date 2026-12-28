from app.api.v1.router import api_router
from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine


settings = get_settings()


# Nucleo central de Run Next.
app = FastAPI(
    title=settings.app_name,
    description="Sistema central de cronometraje deportivo",
    version=settings.app_version,
)


# Informacion general del sistema.
@app.get("/")
def root():
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "mode": "local",
    }


# Verificamos que el nucleo este funcionando.
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "run-next-core",
        "mode": "local",
    }


# Verificamos la conexion con PostgreSQL.
@app.get("/api/health/database")
def database_health():
    try:
        with engine.connect() as connection:
            row = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()

        if row[0] != "run_next_db" or row[1] != "run_next_user":
            raise HTTPException(
                status_code=503,
                detail="Configuracion de base de datos incorrecta",
            )

        return {
            "status": "ok",
            "database": row[0],
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Base de datos no disponible",
        )


app.include_router(api_router)
