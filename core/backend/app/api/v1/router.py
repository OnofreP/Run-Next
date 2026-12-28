from fastapi import APIRouter

from app.api.v1.events import router as events_router
from app.api.v1.races import router as races_router


api_router = APIRouter(
    prefix="/api/v1",
)

api_router.include_router(
    events_router
)

api_router.include_router(races_router)
