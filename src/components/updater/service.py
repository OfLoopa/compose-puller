from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from src.components.poller.queue import QueuedSnapshot, utc_now
from src.components.updater import docker_ops
from src.components.updater.docker_ops import LogCallback
from src.utils.store import JsonStore


@dataclass(frozen=True)
class AppliedUpdate:
    revision: str
    applied_at: str
    compose_path: str
    backup_dir: str
    backup_results: list[dict[str, Any]]


class Updater:
    def __init__(
        self,
        state_dir: Path,
        stack_workdir: Path,
        stack_compose_file: str,
        backup_dir: Path,
        project_name: str | None,
        pull_images: bool,
        remove_orphans: bool,
        timeout_seconds: int,
    ):
        self.state_dir = state_dir
        self.stack_workdir = stack_workdir
        self.stack_compose_file = stack_compose_file
        self.backup_dir = backup_dir
        self.project_name = project_name
        self.pull_images = pull_images
        self.remove_orphans = remove_orphans
        self.timeout_seconds = timeout_seconds
        self.history_store = JsonStore(state_dir / "updater-history.json")

    def history(self) -> list[dict[str, Any]]:
        return self.history_store.load({"items": []}).get("items", [])

    def applied_revision(self) -> str | None:
        items = self.history()
        return items[0]["revision"] if items else None

    async def apply(self, snapshot: QueuedSnapshot, on_log: LogCallback | None = None) -> AppliedUpdate:
        await self._emit(on_log, f"Validating compose revision {snapshot.revision}")
        if not snapshot.compose_path.exists():
            raise RuntimeError(f"Queued compose file is missing: {snapshot.compose_path}")
        ok, message = await docker_ops.compose_config_ok(snapshot.compose_path.parent, snapshot.compose_path.name)
        if not ok:
            raise RuntimeError(f"Compose file is invalid: {message}")

        backup_path = self.backup_dir / snapshot.revision[:12]
        backup_results: list[dict[str, Any]] = []
        current_compose = self.stack_workdir / self.stack_compose_file
        if current_compose.exists():
            await self._emit(on_log, "Backing up current compose file and named volumes")
            backup_path.mkdir(parents=True, exist_ok=True)
            backup_compose = backup_path / self.stack_compose_file
            backup_compose.write_bytes(current_compose.read_bytes())
            backup_results = await docker_ops.backup_named_volumes(
                current_compose,
                backup_path,
                self.project_name,
                self.timeout_seconds,
            )

        await self._emit(on_log, f"Installing compose file into {self.stack_workdir}")
        docker_ops.copy_compose(snapshot.compose_path, self.stack_workdir, self.stack_compose_file)

        if self.pull_images:
            await self._emit(on_log, "Pulling compose images")
            ok, message = await docker_ops.compose_pull(
                self.stack_workdir,
                self.stack_compose_file,
                self.timeout_seconds,
                self.project_name,
                on_log,
            )
            if not ok:
                raise RuntimeError(f"Compose pull failed: {message}")

        await self._emit(on_log, "Starting compose stack")
        ok, message = await docker_ops.compose_up(
            self.stack_workdir,
            self.stack_compose_file,
            self.project_name,
            self.remove_orphans,
            self.timeout_seconds,
            on_log,
        )
        if not ok:
            raise RuntimeError(f"Compose up failed: {message}")

        applied = AppliedUpdate(
            revision=snapshot.revision,
            applied_at=utc_now(),
            compose_path=str(self.stack_workdir / self.stack_compose_file),
            backup_dir=str(backup_path),
            backup_results=backup_results,
        )
        self._record(applied)
        await self._emit(on_log, f"Applied revision {snapshot.revision}")
        return applied

    async def health(self) -> dict[str, Any]:
        docker_ok, docker_message = await docker_ops.docker_ok()
        compose_path = self.stack_workdir / self.stack_compose_file
        stack: list[dict[str, Any]] = []
        stack_error = None
        if compose_path.exists():
            try:
                stack = await docker_ops.compose_ps(
                    self.stack_workdir,
                    self.stack_compose_file,
                    self.project_name,
                )
            except Exception as exc:
                stack_error = str(exc)
        return {
            "docker_ok": docker_ok,
            "docker_message": docker_message,
            "compose_file_exists": compose_path.exists(),
            "applied_revision": self.applied_revision(),
            "stack": stack,
            "stack_error": stack_error,
        }

    async def compose_status(self) -> dict[str, Any]:
        compose_path = self.stack_workdir / self.stack_compose_file
        if not compose_path.exists():
            return {
                "compose_file_exists": False,
                "compose_path": str(compose_path),
                "config_ok": False,
                "config_message": "Compose file has not been installed yet",
                "project_name": self.project_name,
                "services": [],
            }

        config_ok, config_message = await docker_ops.compose_config_ok(
            self.stack_workdir,
            self.stack_compose_file,
            self.project_name,
        )
        services: list[dict[str, Any]] = []
        ps_error = None
        if config_ok:
            try:
                services = await docker_ops.compose_ps(
                    self.stack_workdir,
                    self.stack_compose_file,
                    self.project_name,
                )
            except Exception as exc:
                ps_error = str(exc)

        return {
            "compose_file_exists": True,
            "compose_path": str(compose_path),
            "config_ok": config_ok,
            "config_message": config_message,
            "project_name": self.project_name,
            "services": services,
            "ps_error": ps_error,
        }

    def _record(self, applied: AppliedUpdate) -> None:
        items = self.history()
        items.insert(0, asdict(applied))
        self.history_store.save({"items": items})

    async def _emit(self, on_log: LogCallback | None, line: str) -> None:
        if not on_log:
            return
        result = on_log(line)
        if result is not None:
            await result
