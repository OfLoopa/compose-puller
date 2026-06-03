from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SourceSnapshot:
    revision: str
    content: bytes
    source_url: str
    metadata: dict


class PollerSource(ABC):
    @property
    @abstractmethod
    def url(self) -> str:
        """Human-readable source URL."""

    @abstractmethod
    async def fetch(self) -> SourceSnapshot:
        """Fetch the current remote compose snapshot."""
