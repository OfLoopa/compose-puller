from __future__ import annotations

import asyncio
from dataclasses import asdict
from pathlib import Path
from typing import Any
import uuid

from src.components.poller.main import Poller
from src.components.poller.queue import ComposeQueue, QueuedSnapshot, utc_now
from src.components.poller.sources.gitlab import GitLabSource
from src.components.updater.service import Updater
from src.core.settings import Settings, get_settings
from src.utils.store import JsonStore


class UpdateCenter:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.settings.state_dir.mkdir(parents=True, exist_ok=True)
        self.settings.effective_backup_dir.mkdir(parents=True, exist_ok=True)
        self.settings.stack_workdir.mkdir(parents=True, exist_ok=True)

        self.state = JsonStore(self.settings.state_dir / "state.json")
        self.queue = ComposeQueue(self.settings.state_dir / "queue")
        self.source = self._build_source()
        self.poller = Poller(
            source=self.source,
            queue=self.queue,
            interval_seconds=self.settings.poll_interval_seconds,
            on_new_snapshot=self._mark_pending,
        )
        self.updater = Updater(
            state_dir=self.settings.state_dir,
            stack_workdir=self.settings.stack_workdir,
            stack_compose_file=self.settings.stack_compose_file,
            backup_dir=self.settings.effective_backup_dir,
            project_name=self.settings.stack_project_name,
            pull_images=self.settings.update_pull_images,
            remove_orphans=self.settings.update_remove_orphans,
            timeout_seconds=self.settings.update_timeout_seconds,
        )
        self.update_jobs_store = JsonStore(self.settings.state_dir / "update-jobs.json")
        self.update_jobs: dict[str, dict[str, Any]] = {
            job["id"]: job for job in self.update_jobs_store.load({"items": []}).get("items", [])
        }

    def status(self) -> dict[str, Any]:
        state = self.state.load({})
        return {
            "watch_running": self.poller.running,
            "source": {
                "type": "gitlab",
                "base_url": self.source.base_url,
                "url": self.source.url,
                "project_path": self.settings.gitlab_project_path,
                "file_path": self.settings.gitlab_compose_file_path,
                "ref": self.settings.gitlab_ref,
            },
            "pending_revision": state.get("pending_revision"),
            "last_seen_revision": state.get("last_seen_revision"),
            "last_check_at": state.get("last_check_at"),
            "last_error": state.get("last_error") or self.poller.last_error,
            "applied_revision": self.updater.applied_revision(),
            "queue_size": len(self.queue.history()),
            "stack_project_name": self.settings.stack_project_name,
        }

    async def check(self) -> dict[str, Any]:
        try:
            queued = await self.poller.check_once()
            state = self.state.load({})
            state["last_check_at"] = utc_now()
            if queued:
                state["last_seen_revision"] = queued.revision
                state["pending_revision"] = queued.revision
                state["last_error"] = None
                message = "New revision queued"
            else:
                state["last_error"] = None
                message = "No new revision"
            self.state.save(state)
            return {"message": message, "queued": self._snapshot_data(queued) if queued else None}
        except Exception as exc:
            state = self.state.load({})
            state["last_check_at"] = utc_now()
            state["last_error"] = str(exc)
            self.state.save(state)
            raise

    def start_watch(self) -> bool:
        return self.poller.start()

    async def stop_watch(self) -> bool:
        return await self.poller.stop()

    async def update(self, revision: str | None = None, kind: str = "update") -> dict[str, Any]:
        snapshot = self._select_snapshot(revision)
        job = self._create_update_job(kind, snapshot.revision)
        asyncio.create_task(self._run_update_job(job["id"], snapshot))
        return {"job": self._public_job(job)}

    async def apply_now(self, revision: str | None = None) -> dict[str, Any]:
        snapshot = self._select_snapshot(revision)
        applied = await self.updater.apply(snapshot)
        state = self.state.load({})
        state["pending_revision"] = None
        state["applied_revision"] = applied.revision
        state["last_update_at"] = applied.applied_at
        state["last_error"] = None
        self.state.save(state)
        return {"applied": asdict(applied)}

    async def rollback(self) -> dict[str, Any]:
        history = self.updater.history()
        if len(history) < 2:
            raise RuntimeError("No previous applied revision is available")
        previous_revision = history[1]["revision"]
        return await self.update(previous_revision, kind="rollback")

    async def health(self) -> dict[str, Any]:
        return await self.updater.health()

    async def compose_status(self) -> dict[str, Any]:
        return await self.updater.compose_status()

    def poller_history(self) -> list[dict[str, Any]]:
        return self.queue.as_public_history()

    def updater_history(self) -> list[dict[str, Any]]:
        return self.updater.history()

    def update_job(self, job_id: str) -> dict[str, Any] | None:
        job = self.update_jobs.get(job_id)
        return self._public_job(job) if job else None

    def update_job_logs(self, job_id: str, offset: int = 0) -> list[str]:
        job = self.update_jobs.get(job_id)
        if not job:
            return []
        return job["logs"][offset:]

    def update_jobs_history(self) -> list[dict[str, Any]]:
        return [
            self._public_job(job)
            for job in sorted(
                self.update_jobs.values(),
                key=lambda item: item.get("created_at") or "",
                reverse=True,
            )
        ]

    async def bootstrap_watch(self) -> dict[str, Any]:
        result: dict[str, Any] = {"initial_check": None, "watch_started": False, "error": None}
        try:
            result["initial_check"] = await self.check()
            result["watch_started"] = self.start_watch()
            return result
        except Exception as exc:
            result["error"] = str(exc)
            await self.stop_watch()
            state = self.state.load({})
            state["last_error"] = str(exc)
            self.state.save(state)
            return result

    def _build_source(self) -> GitLabSource:
        if not self.settings.gitlab_token:
            raise RuntimeError("GITLAB_TOKEN is required")
        if not self.settings.gitlab_project_path:
            raise RuntimeError("GITLAB_PROJECT_PATH or CONFIG_PROJECT_PATH is required")
        return GitLabSource(
            base_url=self.settings.gitlab_base_url,
            project_path=self.settings.gitlab_project_path,
            file_path=self.settings.gitlab_compose_file_path,
            token=self.settings.gitlab_token,
            ref=self.settings.gitlab_ref,
        )

    async def _mark_pending(self, snapshot: QueuedSnapshot) -> None:
        state = self.state.load({})
        state["last_seen_revision"] = snapshot.revision
        state["pending_revision"] = snapshot.revision
        state["last_check_at"] = utc_now()
        state["last_error"] = None
        self.state.save(state)

    async def _run_update_job(self, job_id: str, snapshot: QueuedSnapshot) -> None:
        job = self.update_jobs[job_id]
        job["status"] = "running"
        job["started_at"] = utc_now()
        self._save_update_jobs()

        async def on_log(line: str) -> None:
            self._append_job_log(job_id, line)

        try:
            applied = await self.updater.apply(snapshot, on_log=on_log)
            state = self.state.load({})
            state["pending_revision"] = None
            state["applied_revision"] = applied.revision
            state["last_update_at"] = applied.applied_at
            state["last_error"] = None
            self.state.save(state)
            job["status"] = "succeeded"
            job["result"] = {"applied": asdict(applied)}
        except Exception as exc:
            state = self.state.load({})
            state["last_error"] = str(exc)
            self.state.save(state)
            job["status"] = "failed"
            job["error"] = str(exc)
            self._append_job_log(job_id, f"ERROR: {exc}")
        finally:
            job["finished_at"] = utc_now()
            self._save_update_jobs()

    def _select_snapshot(self, revision: str | None) -> QueuedSnapshot:
        if revision:
            snapshot = self.queue.get(revision)
        else:
            state = self.state.load({})
            pending = state.get("pending_revision")
            snapshot = self.queue.get(pending) if pending else self.queue.latest()
        if not snapshot:
            raise RuntimeError("No queued compose snapshot is available")
        return snapshot

    def _create_update_job(self, kind: str, revision: str) -> dict[str, Any]:
        job = {
            "id": uuid.uuid4().hex,
            "kind": kind,
            "revision": revision,
            "status": "queued",
            "created_at": utc_now(),
            "started_at": None,
            "finished_at": None,
            "logs": [],
            "result": None,
            "error": None,
        }
        self.update_jobs[job["id"]] = job
        self._save_update_jobs()
        return job

    def _append_job_log(self, job_id: str, line: str) -> None:
        job = self.update_jobs.get(job_id)
        if not job:
            return
        job["logs"].append(line)
        self._save_update_jobs()

    def _save_update_jobs(self) -> None:
        items = sorted(
            self.update_jobs.values(),
            key=lambda item: item.get("created_at") or "",
            reverse=True,
        )
        self.update_jobs_store.save({"items": items})

    def _public_job(self, job: dict[str, Any] | None) -> dict[str, Any] | None:
        if not job:
            return None
        return {key: value for key, value in job.items() if key != "logs"} | {"log_count": len(job["logs"])}

    def _snapshot_data(self, snapshot: QueuedSnapshot | None) -> dict[str, Any] | None:
        if not snapshot:
            return None
        return {
            "revision": snapshot.revision,
            "compose_path": str(Path(snapshot.compose_path)),
            "queued_at": snapshot.queued_at,
            "source_url": snapshot.source_url,
            "metadata": snapshot.metadata,
        }
