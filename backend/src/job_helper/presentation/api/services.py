"""The use cases the routes can call, already connected by `bootstrap.py`."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request


@dataclass(frozen=True)
class ApiServices:
    """One callable per use case."""

    check_health: Callable[[], None]


def _get_services(request: Request) -> ApiServices:
    return request.app.state.services


Services = Annotated[ApiServices, Depends(_get_services)]
