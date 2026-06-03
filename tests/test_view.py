import asyncio

from starlette.requests import Request

from src.api.v1.routes import view


class FakeCenter:
    def status(self):
        return {
            "watch_running": False,
            "queue_size": 0,
            "source": {
                "url": "https://gitlab.example/group/project/-/raw/main/docker/docker-compose.yml",
                "project_path": "group/project",
                "file_path": "docker/docker-compose.yml",
                "ref": "main",
            },
        }

    async def health(self):
        return {"docker_ok": True, "docker_message": '{"b":2,"a":1}', "compose_file_exists": False, "stack": []}

    def poller_history(self):
        return []

    def updater_history(self):
        return []

    def update_jobs_history(self):
        return []


def test_view_index_returns_template_response():
    request = Request({"type": "http", "method": "GET", "path": "/ui", "headers": []})

    response = asyncio.run(view.index(request=request, center=FakeCenter()))

    assert response.template.name == "index.html"
    assert response.context["status"]["queue_size"] == 0
    assert response.context["health"]["docker_ok"] is True
    assert response.context["update_jobs"] == []
    assert response.context["source_links"]["project"] == "https://gitlab.example/group/project"
    assert (
        response.context["source_links"]["file"]
        == "https://gitlab.example/group/project/-/blob/main/docker/docker-compose.yml?ref_type=heads"
    )
    assert response.context["source_links"]["ref"] == "https://gitlab.example/group/project/-/tree/main?ref_type=heads"
    assert response.context["docker_message"] == '{\n  "a": 1,\n  "b": 2\n}'
