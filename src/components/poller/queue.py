from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.components.poller.sources.sources import SourceSnapshot
from src.utils.store import JsonStore


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class QueuedSnapshot:
    revision: str
    compose_path: Path
    queued_at: str
    source_url: str
    metadata: dict[str, Any]


class ComposeQueue:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.items_dir = self.root / "items"
        self.index = JsonStore(self.root / "index.json")
        self.items_dir.mkdir(parents=True, exist_ok=True)

    def add(self, snapshot: SourceSnapshot) -> QueuedSnapshot:
        item_dir = self.items_dir / self._safe_revision(snapshot.revision)
        item_dir.mkdir(parents=True, exist_ok=True)
        compose_path = item_dir / "docker-compose.yml"
        compose_path.write_bytes(snapshot.content)
        queued = QueuedSnapshot(
            revision=snapshot.revision,
            compose_path=compose_path,
            queued_at=utc_now(),
            source_url=snapshot.source_url,
            metadata=snapshot.metadata,
        )
        (item_dir / "metadata.json").write_text(self._json_text(queued))

        index = self.index.load({"items": []})
        items = [item for item in index.get("items", []) if item.get("revision") != queued.revision]
        items.insert(0, self._public_dict(queued))
        self.index.save({"items": items})
        return queued

    def latest(self) -> QueuedSnapshot | None:
        items = self.history()
        return items[0] if items else None

    def get(self, revision: str) -> QueuedSnapshot | None:
        for item in self.history():
            if item.revision == revision:
                return item
        return None

    def history(self) -> list[QueuedSnapshot]:
        index = self.index.load({"items": []})
        return [self._from_dict(item) for item in index.get("items", [])]

    def as_public_history(self) -> list[dict[str, Any]]:
        return [self._public_dict(item) for item in self.history()]

    def contains(self, revision: str) -> bool:
        return self.get(revision) is not None

    def _from_dict(self, item: dict[str, Any]) -> QueuedSnapshot:
        compose_path = Path(item["compose_path"])
        if not compose_path.exists():
            local_compose_path = self.items_dir / self._safe_revision(item["revision"]) / "docker-compose.yml"
            if local_compose_path.exists():
                compose_path = local_compose_path.resolve()
        return QueuedSnapshot(
            revision=item["revision"],
            compose_path=compose_path,
            queued_at=item["queued_at"],
            source_url=item["source_url"],
            metadata=item.get("metadata", {}),
        )

    def _public_dict(self, item: QueuedSnapshot) -> dict[str, Any]:
        data = asdict(item)
        data["compose_path"] = str(item.compose_path.resolve())
        return data

    def _json_text(self, item: QueuedSnapshot) -> str:
        import json

        return json.dumps(self._public_dict(item), indent=2, sort_keys=True)

    def _safe_revision(self, revision: str) -> str:
        return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in revision)[:128]
