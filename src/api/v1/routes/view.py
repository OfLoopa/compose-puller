import json
from pathlib import Path
from urllib.parse import quote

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
    source_links = _source_links(status.get("source", {}))
    docker_message = _pretty_json_text(health.get("docker_message", ""))
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "status": status,
            "health": health,
            "poller_history": center.poller_history(),
            "updater_history": center.updater_history(),
            "update_jobs": center.update_jobs_history(),
            "source_links": source_links,
            "docker_message": docker_message,
        },
    )


def _source_links(source: dict) -> dict[str, str | None]:
    base_url = (source.get("base_url") or source.get("url") or "").rstrip("/")
    raw_marker = "/-/raw/"
    if raw_marker in base_url:
        base_url = base_url.split(raw_marker, 1)[0]
    project_path = source.get("project_path") or ""
    file_path = source.get("file_path") or ""
    ref = source.get("ref") or ""
    if not base_url:
        return {"url": None, "project": None, "file": None, "ref": None}

    project = quote(project_path, safe="/")
    file = quote(file_path, safe="/")
    ref_part = quote(ref, safe="")
    if project and base_url.endswith(f"/{project}"):
        project_url = base_url
    else:
        project_url = f"{base_url}/{project}" if project else base_url
    ref_url = f"{project_url}/-/tree/{ref_part}?ref_type=heads" if project and ref else None
    file_url = f"{project_url}/-/blob/{ref_part}/{file}?ref_type=heads" if project and ref and file else None
    return {
        "url": source.get("url") or base_url,
        "project": project_url if project else None,
        "file": file_url,
        "ref": ref_url,
    }


def _pretty_json_text(value: str) -> str:
    if not value:
        return ""
    try:
        return json.dumps(json.loads(value), indent=2, sort_keys=True)
    except (TypeError, json.JSONDecodeError):
        return value
