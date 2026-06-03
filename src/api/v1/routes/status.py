from fastapi import APIRouter, Depends

from src.api.v1.deps import get_center
from src.api.v1.schemas import ApiResult
from src.core.center import UpdateCenter


router = APIRouter(tags=["status"])


@router.get("/status", response_model=ApiResult)
async def status(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Status", data=center.status())


@router.get("/health", response_model=ApiResult)
async def health(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Health", data=await center.health())


@router.get("/compose-status", response_model=ApiResult)
async def compose_status(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Compose status", data=await center.compose_status())
