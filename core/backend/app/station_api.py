"""API HTTPS de estaciones. No publica administración, ni códigos de emisión."""

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.db.station_session import station_db
from app.schemas.station import ManualPassRequest, StationPairRequest
from app.services.station_passage_service import record_manual, receipt_response
from app.services.station_service import (
    StationError, active_assignment, authenticate, redeem_code, station_config,
)

app = FastAPI(title="Run Next Stations", docs_url=None,
              redoc_url=None, openapi_url=None)


@app.middleware("http")
async def private_https(request: Request, call_next):
    if request.url.scheme != "https":
        return JSONResponse(status_code=403,
                            content={"detail": "Conexión HTTPS obligatoria"},
                            headers={"Cache-Control": "no-store"})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, _error: RequestValidationError):
    # La validación estándar puede incluir el contenido de secretos inválidos.
    return JSONResponse(status_code=422, content={"detail": "Solicitud de estación no válida"})


def handle_error(error):
    if isinstance(error, StationError):
        raise HTTPException(error.status_code, error.detail) from None
    if isinstance(error, IntegrityError):
        raise HTTPException(409, "Conflicto de vinculación; conserva tu identidad y reintenta") from None
    if isinstance(error, (SQLAlchemyError, RuntimeError)):
        raise HTTPException(503, "Núcleo de estaciones no disponible") from None
    raise error


@app.post("/station/v1/pair")
def pair(data: StationPairRequest):
    try:
        with station_db() as db:
            device, assignment = redeem_code(db, data)
            result = station_config(db, device, assignment)
        return result
    except (StationError, SQLAlchemyError, RuntimeError) as error:
        handle_error(error)


@app.get("/station/v1/config")
def config(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Credencial de instalación requerida")
    try:
        with station_db() as db:
            device = authenticate(db, authorization[7:])
            assignment = active_assignment(db, device.id)
            result = station_config(db, device, assignment)
        return result
    except (StationError, SQLAlchemyError, RuntimeError) as error:
        handle_error(error)


@app.get("/station/v1/health")
def health():
    return {"status": "ok", "service": "run-next-stations"}


@app.post("/station/v1/pass")
def passage(data: ManualPassRequest, authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Credencial de instalación requerida")
    try:
        with station_db() as db:
            result = receipt_response(record_manual(db, authorization[7:], data))
        return result
    except (StationError, SQLAlchemyError, RuntimeError) as error:
        handle_error(error)
