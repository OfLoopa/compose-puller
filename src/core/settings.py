from functools import lru_cache
import os
from pathlib import Path

from pydantic import BaseModel, Field


class Settings(BaseModel):
    app_name: str = "Update Center"
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=9876)

    state_dir: Path = Field(default=Path("/var/lib/update-center"))
    backup_dir: Path | None = None

    gitlab_base_url: str = Field(default="https://gitlab.com")
    gitlab_token: str = Field(default="")
    gitlab_project_path: str = Field(default="")
    gitlab_compose_file_path: str = Field(default="docker-compose.yml")
    gitlab_ref: str = Field(default="main")

    poll_interval_seconds: int = Field(default=60)

    stack_workdir: Path = Field(default=Path("/srv/machine-stack"))
    stack_compose_file: str = Field(default="docker-compose.yml")
    stack_project_name: str | None = None
    update_pull_images: bool = True
    update_remove_orphans: bool = True
    update_timeout_seconds: int = 300

    @property
    def effective_backup_dir(self) -> Path:
        return self.backup_dir or self.state_dir / "backups"


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


@lru_cache
def get_settings() -> Settings:
    project_path = os.getenv("GITLAB_PROJECT_PATH") or os.getenv("CONFIG_PROJECT_PATH") or ""
    compose_file = (
        os.getenv("GITLAB_COMPOSE_FILE_PATH")
        or os.getenv("CONFIG_FILE_PATH")
        or "docker-compose.yml"
    )
    ref = os.getenv("GITLAB_REF") or os.getenv("CONFIG_REF") or "main"
    return Settings(
        host=os.getenv("UPDATE_CENTER_HOST", "0.0.0.0"),
        port=int(os.getenv("UPDATE_CENTER_PORT", "9876")),
        state_dir=Path(os.getenv("STATE_DIR", "/var/lib/update-center")),
        backup_dir=Path(os.environ["BACKUP_DIR"]) if os.getenv("BACKUP_DIR") else None,
        gitlab_base_url=os.getenv("GITLAB_BASE_URL", "https://gitlab.com"),
        gitlab_token=os.getenv("GITLAB_TOKEN", ""),
        gitlab_project_path=project_path,
        gitlab_compose_file_path=compose_file,
        gitlab_ref=ref,
        poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "60")),
        stack_workdir=Path(os.getenv("STACK_WORKDIR", "/srv/machine-stack")),
        stack_compose_file=os.getenv("STACK_COMPOSE_FILE", "docker-compose.yml"),
        stack_project_name=(
            os.getenv("STACK_PROJECT_NAME")
            or os.getenv("COMPOSE_PROJECT_NAME")
            or None
        ),
        update_pull_images=_env_bool("UPDATE_PULL_IMAGES", True),
        update_remove_orphans=_env_bool("UPDATE_REMOVE_ORPHANS", True),
        update_timeout_seconds=int(os.getenv("UPDATE_TIMEOUT_SECONDS", "300")),
    )
