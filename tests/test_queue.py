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
