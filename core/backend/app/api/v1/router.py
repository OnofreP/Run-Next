from fastapi import APIRouter

from app.api.v1.events import router as events_router


api_router = APIRouter(
    prefix="/api/v1",
)

api_router.include_router(
    events_router
)
