from fastapi import APIRouter, Depends

from src.api.v1.deps import get_center
from src.api.v1.schemas import ApiResult
from src.core.center import UpdateCenter


router = APIRouter(tags=["poller"])


@router.post("/watch/start", response_model=ApiResult)
async def watch_start(center: UpdateCenter = Depends(get_center)):
    started = center.start_watch()
    return ApiResult(ok=True, message="Watch started" if started else "Watch already running")


@router.post("/watch/stop", response_model=ApiResult)
async def watch_stop(center: UpdateCenter = Depends(get_center)):
    stopped = await center.stop_watch()
    return ApiResult(ok=True, message="Watch stopped" if stopped else "Watch was not running")


@router.post("/check", response_model=ApiResult)
async def check(center: UpdateCenter = Depends(get_center)):
    data = await center.check()
    return ApiResult(ok=True, message=data["message"], data=data)

@router.get("/history", response_model=ApiResult)
async def history(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Poller history", data={"items": center.poller_history()})
