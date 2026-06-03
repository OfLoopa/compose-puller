import asyncio
import json
from dataclasses import dataclass

from src.api.v1.routes import poller, status, updater
from src.api.v1.schemas import UpdateRequest
from src.main import runtime_error_handler


@dataclass
class FakeCenter:
    watch_running: bool = False
    updated_revision: str | None = None

    def status(self):
        return {"watch_running": self.watch_running, "queue_size": 1}

    async def health(self):
        return {"docker_ok": True, "compose_file_exists": True}

    async def compose_status(self):
        return {"compose_file_exists": True, "config_ok": True, "services": []}

    async def check(self):
        return {"message": "New revision queued", "queued": {"revision": "rev-1"}}

    def start_watch(self):
        already_running = self.watch_running
        self.watch_running = True
        return not already_running

    async def stop_watch(self):
        was_running = self.watch_running
        self.watch_running = False
        return was_running

    def poller_history(self):
        return [{"revision": "rev-1"}]

    async def update(self, revision=None):
        self.updated_revision = revision
        return {"job": {"id": "job-1", "revision": revision or "rev-1", "status": "queued"}}

    def updater_history(self):
        return [{"revision": "rev-1"}]

    def update_jobs_history(self):
        return [{"id": "job-1", "revision": "rev-1", "status": "succeeded", "log_count": 1}]

    async def rollback(self):
        return {"job": {"id": "job-2", "revision": "rev-0", "status": "queued"}}

    def update_job(self, job_id):
        if job_id == "job-1":
            return {"id": "job-1", "revision": "rev-1", "status": "succeeded", "log_count": 1}
        return None

    def update_job_logs(self, job_id, offset=0):
        if job_id == "job-1":
            return ["done"][offset:]
        return []


def test_status_and_health_routes_return_api_results():
    center = FakeCenter()

    status_result = asyncio.run(status.status(center=center))
    health_result = asyncio.run(status.health(center=center))
    compose_result = asyncio.run(status.compose_status(center=center))

    assert status_result.ok is True
    assert status_result.data["queue_size"] == 1
    assert health_result.data["docker_ok"] is True
    assert compose_result.data["config_ok"] is True


def test_poller_routes_check_watch_and_history():
    center = FakeCenter()

    check_result = asyncio.run(poller.check(center=center))
    start_result = asyncio.run(poller.watch_start(center=center))
    already_started = asyncio.run(poller.watch_start(center=center))
    history_result = asyncio.run(poller.history(center=center))
    stop_result = asyncio.run(poller.watch_stop(center=center))

    assert check_result.message == "New revision queued"
    assert start_result.message == "Watch started"
    assert already_started.message == "Watch already running"
    assert history_result.data["items"][0]["revision"] == "rev-1"
    assert stop_result.message == "Watch stopped"


def test_updater_routes_update_history_and_rollback():
    center = FakeCenter()

    update_result = asyncio.run(updater.update(UpdateRequest(revision="rev-1"), center=center))
    history_result = asyncio.run(updater.update_history(center=center))
    rollback_result = asyncio.run(updater.rollback(center=center))

    assert center.updated_revision == "rev-1"
    assert update_result.message == "Update job started"
    assert update_result.data["job"]["revision"] == "rev-1"
    assert history_result.data["items"][0]["revision"] == "rev-1"
    assert rollback_result.data["job"]["revision"] == "rev-0"


def test_updater_job_routes_return_job_and_logs():
    center = FakeCenter()

    jobs_result = asyncio.run(updater.update_jobs(center=center))
    job_result = asyncio.run(updater.update_job("job-1", center=center))
    logs_result = asyncio.run(updater.update_job_logs("job-1", center=center))

    assert jobs_result.data["items"][0]["id"] == "job-1"
    assert job_result.data["job"]["status"] == "succeeded"
    assert logs_result.data["lines"] == ["done"]


def test_runtime_errors_are_rendered_as_api_json():
    response = asyncio.run(runtime_error_handler(None, RuntimeError("boom")))

    assert response.status_code == 400
    assert json.loads(response.body) == {"ok": False, "message": "boom", "data": None}
