from fastapi import APIRouter

from src.api.v1.routes import poller, status, updater


api_router = APIRouter()
api_router.include_router(status.router)
api_router.include_router(poller.router)
api_router.include_router(updater.router)
