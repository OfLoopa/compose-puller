from src.components.poller.queue import ComposeQueue
from src.components.poller.sources.sources import SourceSnapshot


def test_compose_queue_persists_snapshots(tmp_path):
    queue = ComposeQueue(tmp_path / "queue")
    snapshot = SourceSnapshot(
        revision="abc123",
        content=b"services:\n  app:\n    image: nginx\n",
        source_url="https://gitlab.example/group/project/-/raw/main/docker-compose.yml",
        metadata={"provider": "gitlab"},
    )

    queued = queue.add(snapshot)
    reloaded = ComposeQueue(tmp_path / "queue")

    assert queued.compose_path.read_bytes() == snapshot.content
    assert reloaded.latest().revision == "abc123"
    assert reloaded.as_public_history()[0]["metadata"]["provider"] == "gitlab"


def test_compose_queue_recovers_stale_persisted_compose_path(tmp_path):
    queue = ComposeQueue(tmp_path / "queue")
    snapshot = SourceSnapshot(
        revision="abc123",
        content=b"services:\n  app:\n    image: nginx\n",
        source_url="fake://compose",
        metadata={},
    )
    queue.add(snapshot)
    queue.index.save(
        {
            "items": [
                {
                    "revision": "abc123",
                    "compose_path": "/var/lib/update-center/queue/items/abc123/docker-compose.yml",
                    "queued_at": "2026-06-03T00:00:00+00:00",
                    "source_url": "fake://compose",
                    "metadata": {},
                }
            ]
        }
    )

    recovered = queue.latest()

    assert recovered.compose_path == (tmp_path / "queue" / "items" / "abc123" / "docker-compose.yml").resolve()
    assert recovered.compose_path.exists()
