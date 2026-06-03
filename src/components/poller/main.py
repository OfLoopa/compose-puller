import asyncio
from collections.abc import Awaitable, Callable
import contextlib

from src.components.poller.queue import ComposeQueue, QueuedSnapshot
from src.components.poller.sources.sources import PollerSource


SnapshotHandler = Callable[[QueuedSnapshot], Awaitable[None] | None]


class Poller:
    def __init__(
        self,
        source: PollerSource,
        queue: ComposeQueue,
        interval_seconds: int = 60,
        on_new_snapshot: SnapshotHandler | None = None,
    ):
        self.source = source
        self.queue = queue
        self.interval_seconds = interval_seconds
        self.on_new_snapshot = on_new_snapshot
        self._task: asyncio.Task | None = None
        self.last_error: str | None = None

    @property
    def running(self) -> bool:
        return bool(self._task and not self._task.done())

    def start(self) -> bool:
        if self.running:
            return False
        self._task = asyncio.create_task(self._loop())
        return True

    async def stop(self) -> bool:
        if not self.running:
            return False
        assert self._task is not None
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        return True

    async def check_once(self) -> QueuedSnapshot | None:
        snapshot = await self.source.fetch()
        if self.queue.contains(snapshot.revision):
            return None
        queued = self.queue.add(snapshot)
        if self.on_new_snapshot:
            result = self.on_new_snapshot(queued)
            if result is not None:
                await result
        return queued

    async def _loop(self) -> None:
        while True:
            try:
                await self.check_once()
                self.last_error = None
            except Exception as exc:
                self.last_error = str(exc)
            await asyncio.sleep(self.interval_seconds)
        
