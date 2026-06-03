import asyncio

from fastapi import APIRouter, Depends, WebSocket

from src.api.v1.deps import get_center
from src.api.v1.schemas import ApiResult, UpdateRequest
from src.core.center import UpdateCenter


router = APIRouter(tags=["updater"])


@router.post("/update", response_model=ApiResult)
async def update(payload: UpdateRequest | None = None, center: UpdateCenter = Depends(get_center)):
    revision = payload.revision if payload else None
    data = await center.update(revision)
    return ApiResult(ok=True, message="Update job started", data=data)


@router.post("/rollback", response_model=ApiResult)
async def rollback(center: UpdateCenter = Depends(get_center)):
    data = await center.rollback()
    return ApiResult(ok=True, message="Rollback completed", data=data)


@router.get("/update/history", response_model=ApiResult)
async def update_history(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Updater history", data={"items": center.updater_history()})


@router.get("/update/jobs", response_model=ApiResult)
async def update_jobs(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Update jobs", data={"items": center.update_jobs_history()})


@router.get("/update/jobs/{job_id}", response_model=ApiResult)
async def update_job(job_id: str, center: UpdateCenter = Depends(get_center)):
    job = center.update_job(job_id)
    if not job:
        raise RuntimeError(f"Update job not found: {job_id}")
    return ApiResult(ok=True, message="Update job", data={"job": job})


@router.get("/update/jobs/{job_id}/logs", response_model=ApiResult)
async def update_job_logs(job_id: str, offset: int = 0, center: UpdateCenter = Depends(get_center)):
    if not center.update_job(job_id):
        raise RuntimeError(f"Update job not found: {job_id}")
    return ApiResult(
        ok=True,
        message="Update job logs",
        data={"offset": offset, "lines": center.update_job_logs(job_id, offset)},
    )


@router.websocket("/update/jobs/{job_id}/logs/ws")
async def update_job_logs_ws(websocket: WebSocket, job_id: str, center: UpdateCenter = Depends(get_center)):
    await websocket.accept()
    offset = 0
    while True:
        job = center.update_job(job_id)
        if not job:
            await websocket.send_json({"type": "error", "message": f"Update job not found: {job_id}"})
            await websocket.close()
            return

        lines = center.update_job_logs(job_id, offset)
        for line in lines:
            await websocket.send_json({"type": "log", "line": line, "offset": offset})
            offset += 1

        if job["status"] in {"succeeded", "failed"}:
            await websocket.send_json({"type": "done", "job": job})
            await websocket.close()
            return

        await asyncio.sleep(0.5)
