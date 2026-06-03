from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from src.api.v1.deps import get_center
from src.api.v1.router import api_router
from src.api.v1.routes import view
from src.api.v1.schemas import ApiResult, UpdateRequest
from src.core.center import UpdateCenter


app = FastAPI(title="Update Center")
app.include_router(api_router, prefix="/api")
app.include_router(view.router, prefix="/ui", tags=["ui"])
app.mount(
    "/static",
    StaticFiles(directory=str(Path(__file__).resolve().parent / "static")),
    name="static",
)


@app.on_event("startup")
async def startup_watch():
    try:
        center = get_center()
        app.state.bootstrap_watch = await center.bootstrap_watch()
    except Exception as exc:
        app.state.bootstrap_watch = {"initial_check": None, "watch_started": False, "error": str(exc)}


@app.on_event("shutdown")
async def shutdown_watch():
    try:
        await get_center().stop_watch()
    except Exception:
        pass


@app.exception_handler(RuntimeError)
async def runtime_error_handler(_, exc: RuntimeError):
    return JSONResponse(
        status_code=400,
        content=ApiResult(ok=False, message=str(exc)).model_dump(),
    )


@app.get("/", response_model=ApiResult)
async def root():
    return ApiResult(ok=True, message="Update Center API", data={"docs": "/docs", "api": "/api"})


@app.get("/status", response_model=ApiResult, tags=["compatibility"])
async def status_compat(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Status", data=center.status())


@app.get("/health", response_model=ApiResult, tags=["compatibility"])
async def health_compat(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Health", data=await center.health())


@app.get("/compose-status", response_model=ApiResult, tags=["compatibility"])
async def compose_status_compat(center: UpdateCenter = Depends(get_center)):
    return ApiResult(ok=True, message="Compose status", data=await center.compose_status())


@app.post("/check", response_model=ApiResult, tags=["compatibility"])
async def check_compat(center: UpdateCenter = Depends(get_center)):
    data = await center.check()
    return ApiResult(ok=True, message=data["message"], data=data)


@app.post("/watch/start", response_model=ApiResult, tags=["compatibility"])
async def watch_start_compat(center: UpdateCenter = Depends(get_center)):
    started = center.start_watch()
    return ApiResult(ok=True, message="Watch started" if started else "Watch already running")


@app.post("/watch/stop", response_model=ApiResult, tags=["compatibility"])
async def watch_stop_compat(center: UpdateCenter = Depends(get_center)):
    stopped = await center.stop_watch()
    return ApiResult(ok=True, message="Watch stopped" if stopped else "Watch was not running")


@app.post("/update", response_model=ApiResult, tags=["compatibility"])
async def update_compat(payload: UpdateRequest | None = None, center: UpdateCenter = Depends(get_center)):
    data = await center.update(payload.revision if payload else None)
    return ApiResult(ok=True, message="Update job started", data=data)


@app.post("/rollback", response_model=ApiResult, tags=["compatibility"])
async def rollback_compat(center: UpdateCenter = Depends(get_center)):
    data = await center.rollback()
    return ApiResult(ok=True, message="Rollback completed", data=data)
