"""Requests to a job source: one at a time, paced, with limits.

The addresses carry the job titles, so no error or log may repeat them. Every error is raised
`from None`, because those of `httpx` and of JSON hold the address or the answer.
"""

import json
import logging
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Literal

import httpx

from job_helper.shared.errors import OfferSourceUnavailableError

_TIMEOUT_SECONDS = 20.0
_SECONDS_BETWEEN_REQUESTS = 1.0
_SECONDS_BEFORE_SECOND_TRY = 5
_MAX_RETRY_AFTER_SECONDS = 60
# A longer wait asked by a source is kept as this one.
_MAX_SAVED_WAIT = timedelta(hours=24)
_MAX_ANSWER_BYTES = 5 * 1024 * 1024

# At INFO, `httpx` logs the whole address of each request.
logging.getLogger("httpx").setLevel(logging.WARNING)


def build_http_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """The HTTP client of a source. It follows no redirect. Tests give a fake `transport`."""
    return httpx.Client(transport=transport, timeout=_TIMEOUT_SECONDS, follow_redirects=False)


class SourceClient:
    """Reads JSON from one source. Make a new one for each `fetch`."""

    def __init__(
        self,
        source: str,
        client: httpx.Client,
        clock: Callable[[], float],
        sleep: Callable[[float], None],
        now: Callable[[], datetime],
    ) -> None:
        self._source = source
        self._client = client
        self._clock = clock
        self._sleep = sleep
        self._now = now
        self._last_start: float | None = None
        self._has_waited_for_limit = False

    def get_json(
        self, url: str, params: Mapping[str, str | int], *, skip_bad_request: bool = False
    ) -> dict | None:
        """Return the JSON object of the answer, or raise `OfferSourceUnavailableError`.

        With `skip_bad_request`, an answer 400 returns `None`.
        """
        status, body = self._request(url, params)
        if status == 400 and skip_bad_request:
            return None
        if status != 200:
            raise self._failure("bad_answer")
        try:
            answer = json.loads(body)
        except (ValueError, RecursionError):
            raise self._failure("bad_answer") from None
        if not isinstance(answer, dict):
            raise self._failure("bad_answer")
        return answer

    def _request(self, url: str, params: Mapping[str, str | int]) -> tuple[int, bytes]:
        """Send the request until it has an answer: the status and, for a 200, the body.

        Without an answer it is tried once more. A 429 is waited for as `_wait_for_limit` says.
        """
        is_second_try = False
        while True:
            status, retry_after, body = self._send(url, params)
            if status is None or status >= 500:
                if is_second_try:
                    raise self._failure("no_answer")
                is_second_try = True
                self._sleep(_SECONDS_BEFORE_SECOND_TRY)
            elif status == 429:
                self._wait_for_limit(retry_after)
            else:
                return status, body

    def _send(
        self, url: str, params: Mapping[str, str | int]
    ) -> tuple[int | None, str | None, bytes]:
        """One request: the status, the `Retry-After` header and, for a 200, the body.

        The status is `None` when no answer arrived.
        """
        self._keep_pace()
        # A cookie from an earlier answer is not sent back.
        self._client.cookies.clear()
        body = bytearray()
        try:
            with self._client.stream("GET", url, params=params) as response:
                if response.status_code == 200:
                    for chunk in response.iter_bytes():
                        body += chunk
                        if len(body) > _MAX_ANSWER_BYTES:
                            raise self._failure("bad_answer")
                return response.status_code, response.headers.get("Retry-After"), bytes(body)
        except httpx.TransportError:
            return None, None, b""
        except httpx.HTTPError:
            raise self._failure("bad_answer") from None

    def _keep_pace(self) -> None:
        """Wait until a second has passed since the last request started."""
        if self._last_start is not None:
            wait = self._last_start + _SECONDS_BETWEEN_REQUESTS - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last_start = self._clock()

    def _wait_for_limit(self, retry_after: str | None) -> None:
        """Wait what the source asks, only once and only for a short wait."""
        is_seconds = retry_after is not None and re.fullmatch(r"[0-9]{1,3}", retry_after)
        if (
            self._has_waited_for_limit
            or not is_seconds
            or int(retry_after) > _MAX_RETRY_AFTER_SECONDS
        ):
            raise self._failure("rate_limited", _read_retry_at(retry_after, self._now()))
        self._has_waited_for_limit = True
        self._sleep(int(retry_after))

    def _failure(
        self,
        reason: Literal["no_answer", "rate_limited", "bad_answer"],
        retry_at: datetime | None = None,
    ) -> OfferSourceUnavailableError:
        return OfferSourceUnavailableError(self._source, reason, retry_at)


def _read_retry_at(retry_after: str | None, now: datetime) -> datetime | None:
    """The time a `Retry-After` header gives, as seconds or as an HTTP date.

    At most a day ahead. `None` for a header that is missing, past, zero or unreadable:
    no time is guessed.
    """
    if retry_after is None:
        return None
    latest = now + _MAX_SAVED_WAIT
    try:
        if re.fullmatch(r"[0-9]+", retry_after):
            seconds = min(int(retry_after), _MAX_SAVED_WAIT.total_seconds())
            retry_at = now + timedelta(seconds=seconds)
        else:
            retry_at = parsedate_to_datetime(retry_after)
            # A date without a time zone is read as UTC, as HTTP dates are.
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=UTC)
        if retry_at <= now:
            return None
        return min(retry_at, latest).astimezone(UTC).replace(microsecond=0)
    except (ValueError, OverflowError):
        return None
