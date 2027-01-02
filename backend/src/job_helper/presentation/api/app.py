"""Build the FastAPI application from its use cases."""

import logging
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi_offline import FastAPIOffline

from job_helper.presentation.api.error_responses import register_error_handlers
from job_helper.presentation.api.origin_guard import OriginGuard
from job_helper.presentation.api.routes import health, offers, profiles, resumes, searches
from job_helper.presentation.api.services import ApiServices
from job_helper.shared.errors import JobHelperError

_LOCAL_HOSTS = ["127.0.0.1", "localhost"]
_log = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Mark the searches that were cut off, and stop the running one at the end."""
    services: ApiServices = app.state.services
    if services.searches is None:
        yield
        return
    try:
        services.searches.interrupt_unfinished()
    except JobHelperError as error:
        # The API starts anyway: the next search marks them.
        _log.warning("The unfinished searches were not marked: %s", error.code)
    yield
    services.searches.close()


def create_app(
    services: ApiServices, *, allowed_origins: Iterable[str], web_origins: Iterable[str] = ()
) -> FastAPI:
    """Connect the routes, the error responses and the checks on who is calling.

    `allowed_origins` are the addresses of the API itself. `web_origins` are the addresses of
    the web app: they are also allowed, and the browser lets them read the answers (CORS).
    """
    web_origins = frozenset(web_origins)
    # FastAPI's own page loads its scripts from a public server, and a script there could
    # read the CV. This one serves them from this machine.
    app = FastAPIOffline(
        redoc_url=None, title="job-helper API", version="2.0.0-dev", lifespan=_lifespan
    )
    app.state.services = services
    register_error_handlers(app, web_origins=web_origins)
    # The last middleware added runs first: the host check, then the origin guard, then CORS.
    # With the guard before CORS, a preflight from another website gets ORIGIN_NOT_ALLOWED.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=web_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(OriginGuard, allowed_origins=web_origins.union(allowed_origins))
    # Another website can point its own domain at 127.0.0.1; the Host header gives it away.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_LOCAL_HOSTS)
    app.include_router(health.router)
    app.include_router(resumes.router)
    app.include_router(profiles.router)
    app.include_router(offers.router)
    app.include_router(searches.router)
    return app
