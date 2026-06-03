import asyncio

from starlette.requests import Request

from src.api.v1.routes import view


class FakeCenter:
    def status(self):
        return {
            "watch_running": False,
            "queue_size": 0,
            "source": {"project_path": "group/project", "file_path": "docker-compose.yml", "ref": "main"},
        }

    async def health(self):
        return {"docker_ok": True, "compose_file_exists": False, "stack": []}

    def poller_history(self):
        return []

    def updater_history(self):
        return []


def test_view_index_returns_template_response():
    request = Request({"type": "http", "method": "GET", "path": "/ui", "headers": []})

    response = asyncio.run(view.index(request=request, center=FakeCenter()))

    assert response.template.name == "index.html"
    assert response.context["status"]["queue_size"] == 0
    assert response.context["health"]["docker_ok"] is True
