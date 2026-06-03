import asyncio
from pathlib import Path

import pytest

from src.components.poller.queue import QueuedSnapshot
from src.components.updater import docker_ops
from src.components.updater.service import Updater


def queued_snapshot(tmp_path, revision="rev-1"):
    item_dir = tmp_path / "queue" / revision
    item_dir.mkdir(parents=True)
    compose_path = item_dir / "docker-compose.yml"
    compose_path.write_text("services:\n  app:\n    image: nginx\n")
    return QueuedSnapshot(
        revision=revision,
        compose_path=compose_path,
        queued_at="2026-06-03T00:00:00+00:00",
        source_url="fake://compose",
        metadata={},
    )


def updater(tmp_path, pull_images=True):
    return Updater(
        state_dir=tmp_path / "state",
        stack_workdir=tmp_path / "stack",
        stack_compose_file="docker-compose.yml",
        backup_dir=tmp_path / "backups",
        project_name="machine",
        pull_images=pull_images,
        remove_orphans=True,
        timeout_seconds=30,
    )


def test_updater_applies_initial_compose_without_backup(tmp_path, monkeypatch):
    calls = []

    async def compose_config_ok(_workdir: Path, _compose_file: str):
        calls.append("config")
        return True, "ok"

    async def compose_pull(_workdir: Path, _compose_file: str, _timeout: int, _project_name=None, _on_log=None):
        calls.append("pull")
        return True, "ok"

    async def compose_up(_workdir: Path, _compose_file: str, _project_name: str, _remove_orphans: bool, _timeout: int, _on_log=None):
        calls.append("up")
        return True, "ok"

    monkeypatch.setattr(docker_ops, "compose_config_ok", compose_config_ok)
    monkeypatch.setattr(docker_ops, "compose_pull", compose_pull)
    monkeypatch.setattr(docker_ops, "compose_up", compose_up)

    service = updater(tmp_path)
    applied = asyncio.run(service.apply(queued_snapshot(tmp_path)))

    assert applied.revision == "rev-1"
    assert calls == ["config", "pull", "up"]
    assert (tmp_path / "stack" / "docker-compose.yml").exists()
    assert service.applied_revision() == "rev-1"


def test_updater_backs_up_existing_compose_and_volumes(tmp_path, monkeypatch):
    calls = []
    stack_compose = tmp_path / "stack" / "docker-compose.yml"
    stack_compose.parent.mkdir()
    stack_compose.write_text("volumes:\n  data:\n")

    async def compose_config_ok(_workdir: Path, _compose_file: str):
        return True, "ok"

    async def compose_pull(_workdir: Path, _compose_file: str, _timeout: int, _project_name=None, _on_log=None):
        return True, "ok"

    async def compose_up(_workdir: Path, _compose_file: str, _project_name: str, _remove_orphans: bool, _timeout: int, _on_log=None):
        return True, "ok"

    async def backup_named_volumes(compose_path: Path, backup_dir: Path, project_name: str, _timeout: int):
        calls.append((compose_path, backup_dir, project_name))
        return [{"volume": "machine_data", "ok": True}]

    monkeypatch.setattr(docker_ops, "compose_config_ok", compose_config_ok)
    monkeypatch.setattr(docker_ops, "compose_pull", compose_pull)
    monkeypatch.setattr(docker_ops, "compose_up", compose_up)
    monkeypatch.setattr(docker_ops, "backup_named_volumes", backup_named_volumes)

    service = updater(tmp_path)
    applied = asyncio.run(service.apply(queued_snapshot(tmp_path, revision="rev-2")))

    backup_dir = tmp_path / "backups" / "rev-2"
    assert (backup_dir / "docker-compose.yml").read_text() == "volumes:\n  data:\n"
    assert calls == [(stack_compose, backup_dir, "machine")]
    assert applied.backup_results == [{"volume": "machine_data", "ok": True}]


def test_updater_rejects_invalid_compose(tmp_path, monkeypatch):
    async def compose_config_ok(_workdir: Path, _compose_file: str):
        return False, "bad yaml"

    monkeypatch.setattr(docker_ops, "compose_config_ok", compose_config_ok)

    with pytest.raises(RuntimeError, match="Compose file is invalid"):
        asyncio.run(updater(tmp_path).apply(queued_snapshot(tmp_path)))


def test_updater_reports_missing_queued_compose_file(tmp_path):
    snapshot = queued_snapshot(tmp_path)
    snapshot.compose_path.unlink()

    with pytest.raises(RuntimeError, match="Queued compose file is missing"):
        asyncio.run(updater(tmp_path).apply(snapshot))
