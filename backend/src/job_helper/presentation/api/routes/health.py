"""Health route."""

from fastapi import APIRouter

from job_helper.presentation.api.schemas.errors import ErrorResponse
from job_helper.presentation.api.schemas.health import HealthResponse
from job_helper.presentation.api.services import Services

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="Check the API and the database",
    responses={503: {"model": ErrorResponse, "description": "The database does not answer"}},
)
def check_health(services: Services) -> HealthResponse:
    """Answer `ok` for each part, or `DATABASE_UNAVAILABLE` if Postgres does not answer."""
    services.check_health()
    return HealthResponse()
