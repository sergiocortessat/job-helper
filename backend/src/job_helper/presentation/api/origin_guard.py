"""Reject browser requests that come from another website."""

from http import HTTPStatus

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from job_helper.presentation.api.error_responses import error_response


class OriginGuard:
    """Refuse a request whose `Origin` is not one of the allowed addresses.

    CORS alone is not enough: the browser still delivers simple requests, such as a form
    with a file, and only hides the answer. Programs that are not browsers send no `Origin`
    and pass.
    """

    def __init__(self, app: ASGIApp, allowed_origins: frozenset[str]) -> None:
        self._app = app
        self._allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        origin = Headers(scope=scope).get("origin") if scope["type"] != "lifespan" else None
        if origin is None or origin in self._allowed_origins:
            await self._app(scope, receive, send)
            return
        response = error_response(
            HTTPStatus.FORBIDDEN,
            "ORIGIN_NOT_ALLOWED",
            "Requests from this website are not allowed.",
        )
        await response(scope, receive, send)
