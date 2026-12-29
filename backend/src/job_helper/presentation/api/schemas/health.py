"""Response of the health route."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Both parts answer."""

    api: Literal["ok"] = "ok"
    database: Literal["ok"] = "ok"
