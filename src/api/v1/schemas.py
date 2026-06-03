from typing import Any

from pydantic import BaseModel


class ApiResult(BaseModel):
    ok: bool
    message: str
    data: Any | None = None


class UpdateRequest(BaseModel):
    revision: str | None = None
