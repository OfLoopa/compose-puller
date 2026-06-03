import asyncio

from src.components.poller.main import Poller
from src.components.poller.queue import ComposeQueue
from src.components.poller.sources.sources import PollerSource, SourceSnapshot


class FakeSource(PollerSource):
    def __init__(self, snapshots):
        self.snapshots = list(snapshots)
        self.calls = 0

    @property
    def url(self):
        return "fake://compose"

    async def fetch(self):
        snapshot = self.snapshots[min(self.calls, len(self.snapshots) - 1)]
        self.calls += 1
        return snapshot


def snapshot(revision):
    return SourceSnapshot(
        revision=revision,
        content=f"services:\n  app:\n    image: nginx:{revision}\n".encode(),
        source_url="fake://compose",
        metadata={"revision": revision},
    )


def test_poller_queues_new_snapshot_once(tmp_path):
    seen = []
    source = FakeSource([snapshot("rev-1"), snapshot("rev-1")])
    poller = Poller(
        source=source,
        queue=ComposeQueue(tmp_path / "queue"),
        on_new_snapshot=lambda item: seen.append(item.revision),
    )

    async def run():
        return await poller.check_once(), await poller.check_once()

    first, second = asyncio.run(run())

    assert first.revision == "rev-1"
    assert second is None
    assert seen == ["rev-1"]
    assert source.calls == 2


def test_poller_supports_async_new_snapshot_handler(tmp_path):
    seen = []

    async def handler(item):
        seen.append(item.revision)

    poller = Poller(
        source=FakeSource([snapshot("rev-2")]),
        queue=ComposeQueue(tmp_path / "queue"),
        on_new_snapshot=handler,
    )

    queued = asyncio.run(poller.check_once())

    assert queued.revision == "rev-2"
    assert seen == ["rev-2"]
