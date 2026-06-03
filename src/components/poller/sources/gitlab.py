
import base64
from dataclasses import dataclass
import urllib.parse

import httpx

from src.components.poller.sources.sources import PollerSource, SourceSnapshot


@dataclass
class GitLabFile:
    path: str
    ref: str
    content: bytes
    commit_id: str | None = None
    last_commit_id: str | None = None


class GitLabSource(PollerSource):
    def __init__(
        self,
        base_url: str,
        project_path: str,
        file_path: str,
        token: str,
        ref: str = "main",
    ):
        self.base_url = base_url.rstrip("/")
        self.project_path = project_path.strip("/")
        self.file_path = file_path.strip("/")
        self.ref = ref
        self.client = GitLabClient(base_url=self.base_url, token=token)

    @property
    def url(self) -> str:
        project = urllib.parse.quote(self.project_path, safe="/")
        file_path = urllib.parse.quote(self.file_path, safe="/")
        return f"{self.base_url}/{project}/-/raw/{self.ref}/{file_path}"

    async def fetch(self) -> SourceSnapshot:
        gitlab_file = await self.client.get_file(self.project_path, self.file_path, self.ref)
        revision = gitlab_file.last_commit_id or gitlab_file.commit_id
        if not revision:
            revision = f"{self.ref}:{gitlab_file.path}"
        return SourceSnapshot(
            revision=revision,
            content=gitlab_file.content,
            source_url=self.url,
            metadata={
                "provider": "gitlab",
                "project_path": self.project_path,
                "file_path": self.file_path,
                "ref": self.ref,
                "commit_id": gitlab_file.commit_id,
                "last_commit_id": gitlab_file.last_commit_id,
            },
        )


class GitLabClient:
    def __init__(self, base_url: str, token: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _project_id(self, project_path: str) -> str:
        return urllib.parse.quote(project_path, safe="")

    def _file_path(self, file_path: str) -> str:
        return urllib.parse.quote(file_path.strip("/"), safe="")

    async def get_file(self, project_path: str, file_path: str, ref: str = "main") -> GitLabFile:
        url = (
            f"{self.base_url}/api/v4/projects/{self._project_id(project_path)}"
            f"/repository/files/{self._file_path(file_path)}"
        )
        headers = {"PRIVATE-TOKEN": self.token}
        params = {"ref": ref}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.get(url, headers=headers, params=params)
            r.raise_for_status()
            data = r.json()
        return GitLabFile(
            path=file_path,
            ref=ref,
            content=base64.b64decode(data["content"]),
            commit_id=data.get("commit_id"),
            last_commit_id=data.get("last_commit_id"),
        )

    async def list_tree(self, project_path: str, path: str, ref: str = "main") -> list[dict]:
        url = f"{self.base_url}/api/v4/projects/{self._project_id(project_path)}/repository/tree"
        headers = {"PRIVATE-TOKEN": self.token}
        params = {"ref": ref, "path": path.strip("/"), "recursive": "true", "per_page": 100}
        out: list[dict] = []
        page = 1
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            while True:
                params["page"] = page
                r = await client.get(url, headers=headers, params=params)
                r.raise_for_status()
                out.extend(r.json())
                next_page = r.headers.get("x-next-page")
                if not next_page:
                    break
                page = int(next_page)
        return out

    async def download_tree_files(self, project_path: str, root_path: str, ref: str = "main") -> dict[str, bytes]:
        tree = await self.list_tree(project_path, root_path, ref=ref)
        files: dict[str, bytes] = {}
        for item in tree:
            if item.get("type") == "blob":
                p = item["path"]
                files[p] = (await self.get_file(project_path, p, ref=ref)).content
        return files
