"""Shape of every error response."""

from pydantic import BaseModel


class ErrorDetailBody(BaseModel):
    """One problem: the affected field and what is wrong. It never repeats the value."""

    field: str | None
    message: str


class ErrorBody(BaseModel):
    """A stable code, a message for people and the details."""

    code: str
    message: str
    details: list[ErrorDetailBody] = []


class ErrorResponse(BaseModel):
    """Body of every error response."""

    error: ErrorBody
