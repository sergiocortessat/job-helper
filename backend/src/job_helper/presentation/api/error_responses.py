"""Translate errors to HTTP. No response repeats the data that was sent."""

from collections.abc import Iterable
from functools import partial
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from job_helper.presentation.api.schemas.errors import ErrorBody, ErrorDetailBody, ErrorResponse
from job_helper.shared.errors import JobHelperError

_STATUS_BY_KIND = {
    "VALIDATION": HTTPStatus.UNPROCESSABLE_ENTITY,
    "NOT_FOUND": HTTPStatus.NOT_FOUND,
    "CONFLICT": HTTPStatus.CONFLICT,
    "UNAVAILABLE": HTTPStatus.SERVICE_UNAVAILABLE,
}


def error_response(
    status: int, code: str, message: str, details: Iterable[ErrorDetailBody] = ()
) -> JSONResponse:
    """Build the only shape an error response has."""
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=list(details)))
    return JSONResponse(status_code=status, content=body.model_dump())


def register_error_handlers(app: FastAPI, *, web_origins: frozenset[str]) -> None:
    """Connect each kind of failure with its response."""
    app.add_exception_handler(JobHelperError, _job_helper_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, partial(_internal_error, web_origins))


def _job_helper_error(_request: Request, error: JobHelperError) -> JSONResponse:
    status = _STATUS_BY_KIND.get(error.kind, HTTPStatus.INTERNAL_SERVER_ERROR)
    details = [ErrorDetailBody(field=d.field, message=d.message) for d in error.details]
    return error_response(status, error.code, str(error.args[0]), details)


def _invalid_request(_request: Request, error: RequestValidationError) -> JSONResponse:
    # `item["input"]` holds what was sent, which can be the whole CV: it is left out.
    details = [
        ErrorDetailBody(field=".".join(str(part) for part in item["loc"]), message=item["msg"])
        for item in error.errors()
    ]
    return error_response(
        HTTPStatus.UNPROCESSABLE_ENTITY, "INVALID_REQUEST", "The request is not valid.", details
    )


def _http_error(_request: Request, error: HTTPException) -> JSONResponse:
    status = HTTPStatus(error.status_code)
    response = error_response(status, status.name, status.phrase)
    response.headers.update(error.headers or {})
    return response


def _internal_error(
    web_origins: frozenset[str], request: Request, _error: Exception
) -> JSONResponse:
    response = error_response(
        HTTPStatus.INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", "Something failed inside the API."
    )
    # This answer is sent outside the CORS middleware, so the permission is added here.
    # Without it the browser hides the error code from the web app.
    origin = request.headers.get("origin")
    if origin in web_origins:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    return response
