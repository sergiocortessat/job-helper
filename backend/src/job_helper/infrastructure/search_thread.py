"""Runs one search at a time in a thread of the API (implements `SearchRunner`)."""

import threading
from collections.abc import Callable

from job_helper.application.ports import SearchWork
from job_helper.shared.errors import SearchAlreadyRunningError

# A request to a source can take much longer, and closing the API does not wait for it.
_SECONDS_TO_WAIT_ON_CLOSE = 2


class SearchThread:
    """One daemon thread, so that a slow request never keeps the process alive."""

    def __init__(self) -> None:
        # So that of two starts at once only one finds no thread running.
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def launch_search(self, prepare: Callable[[], SearchWork]) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                raise SearchAlreadyRunningError()
            work = prepare()
            self._stop.clear()
            self._thread = threading.Thread(
                target=work, args=(self._stop.is_set,), name="search", daemon=True
            )
            self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=_SECONDS_TO_WAIT_ON_CLOSE)
