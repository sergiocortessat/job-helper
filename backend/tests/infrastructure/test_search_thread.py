"""The thread that runs one search at a time. Events replace sleeps."""

import threading
from collections.abc import Callable

import pytest

from job_helper.infrastructure.search_thread import SearchThread
from job_helper.shared.errors import SearchAlreadyRunningError


def test_the_work_runs_in_a_daemon_thread_and_sees_the_stop_flag() -> None:
    thread = SearchThread()
    seen: dict[str, object] = {}
    finished = threading.Event()

    def work(should_stop: Callable[[], bool]) -> None:
        seen["daemon"] = threading.current_thread().daemon
        seen["stop_before_close"] = should_stop()
        finished.set()

    thread.launch_search(lambda: work)
    assert finished.wait(timeout=5)
    thread.close()
    assert seen == {"daemon": True, "stop_before_close": False}


def test_a_second_start_while_one_runs_is_refused_without_preparing_it() -> None:
    thread = SearchThread()
    started = threading.Event()
    release = threading.Event()

    def work(should_stop: Callable[[], bool]) -> None:
        started.set()
        release.wait(timeout=5)

    thread.launch_search(lambda: work)
    assert started.wait(timeout=5)

    def never_prepared() -> Callable[[Callable[[], bool]], None]:
        pytest.fail("A refused start must not prepare a search.")

    with pytest.raises(SearchAlreadyRunningError):
        thread.launch_search(never_prepared)
    release.set()
    thread.close()


def test_a_start_after_the_first_search_ended_runs_again() -> None:
    thread = SearchThread()
    runs: list[str] = []
    done = threading.Event()

    def work(should_stop: Callable[[], bool]) -> None:
        runs.append("run")
        done.set()

    thread.launch_search(lambda: work)
    assert done.wait(timeout=5)
    done.clear()
    thread.launch_search(lambda: work)
    assert done.wait(timeout=5)
    thread.close()
    assert runs == ["run", "run"]


def test_a_prepare_that_raises_starts_nothing_and_leaves_the_thread_free() -> None:
    thread = SearchThread()

    def refused() -> Callable[[Callable[[], bool]], None]:
        raise ValueError("refused")

    with pytest.raises(ValueError):
        thread.launch_search(refused)

    finished = threading.Event()
    thread.launch_search(lambda: lambda should_stop: finished.set())
    assert finished.wait(timeout=5)
    thread.close()


def test_close_sets_the_stop_flag_the_work_reads_between_requests() -> None:
    thread = SearchThread()
    entered = threading.Event()
    stopped = threading.Event()

    def work(should_stop: Callable[[], bool]) -> None:
        entered.set()
        # Spins until close sets the flag, so close returns at once and no test waits.
        while not should_stop():
            pass
        stopped.set()

    thread.launch_search(lambda: work)
    assert entered.wait(timeout=5)
    thread.close()
    assert stopped.is_set()
