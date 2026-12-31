"""Text that a request may carry, used by every topic."""

from typing import Annotated

from pydantic import AfterValidator, StringConstraints


def _without_null_character(value: str) -> str:
    if "\x00" in value:
        raise ValueError("it has a character that cannot be saved")
    return value


FreeText = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_without_null_character)
]
