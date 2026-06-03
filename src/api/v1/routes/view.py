from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.api.v1.deps import get_center
from src.core.center import UpdateCenter


router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[3] / "templates"))


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
async def index(request: Request, center: UpdateCenter = Depends(get_center)):
    status = center.status()
    health = await center.health()
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "status": status,
            "health": health,
            "poller_history": center.poller_history(),
            "updater_history": center.updater_history(),
        },
    )
