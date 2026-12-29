"""Build the FastAPI application from its use cases."""

from collections.abc import Iterable

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from job_helper.presentation.api.error_responses import register_error_handlers
from job_helper.presentation.api.origin_guard import OriginGuard
from job_helper.presentation.api.routes import health
from job_helper.presentation.api.services import ApiServices

_LOCAL_HOSTS = ["127.0.0.1", "localhost"]


def create_app(services: ApiServices, *, allowed_origins: Iterable[str]) -> FastAPI:
    """Connect the routes, the error responses and the checks on who is calling."""
    app = FastAPI(title="job-helper API", version="2.0.0-dev")
    app.state.services = services
    register_error_handlers(app)
    app.add_middleware(OriginGuard, allowed_origins=frozenset(allowed_origins))
    # Another website can point its own domain at 127.0.0.1; the Host header gives it away.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_LOCAL_HOSTS)
    app.include_router(health.router)
    return app
