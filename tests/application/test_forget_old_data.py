from datetime import UTC, datetime, timedelta

import pytest

from job_helper.application.forget_old_data import FORGET_KEEP_DAYS, forget_old_data
from job_helper.application.forget_result import ForgetCount
from job_helper.shared.errors import DataStoreError, SemanticMemoryError

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
STORE_NAMES = ("offers", "memory", "shortlists", "runs", "tailored")


class FakeStore:
    """Almacén falso: anota cada llamada en `calls` y devuelve un recuento o lanza un error."""

    def __init__(self, name, calls, *, count=None, error=None):
        self.name = name
        self.calls = calls
        self.count = count or ForgetCount(0)
        self.error = error

    def forget_before(self, cutoff, *, dry_run):
        self.calls.append((self.name, cutoff, dry_run))
        if self.error is not None:
            raise self.error
        return self.count


def _run(calls, *, now=NOW, failing=None, counts=None, **kwargs):
    failing = failing or {}
    counts = counts or {}
    stores = {
        name: FakeStore(
            name,
            calls,
            count=counts.get(name),
            error=failing.get(name),
        )
        for name in STORE_NAMES
    }
    return forget_old_data(now, **stores, **kwargs)


def test_forget_keep_days_is_365():
    assert FORGET_KEEP_DAYS == 365


def test_forget_cuts_at_keep_days_before_now():
    calls = []

    result = _run(calls)

    expected = NOW - timedelta(days=365)
    assert result.cutoff == expected
    assert {cutoff for _, cutoff, _ in calls} == {expected}


def test_forget_custom_keep_days_moves_the_cutoff():
    calls = []

    result = _run(calls, keep_days=30)

    expected = NOW - timedelta(days=30)
    assert result.cutoff == expected
    assert {cutoff for _, cutoff, _ in calls} == {expected}


def test_forget_dry_run_passes_the_flag_to_every_store():
    calls = []

    result = _run(calls, dry_run=True)

    assert result.dry_run is True
    assert [dry_run for _, _, dry_run in calls] == [True] * len(STORE_NAMES)


def test_forget_real_run_is_the_default():
    calls = []

    result = _run(calls)

    assert result.dry_run is False
    assert [dry_run for _, _, dry_run in calls] == [False] * len(STORE_NAMES)


def test_forget_visits_stores_in_fixed_order():
    calls = []

    result = _run(calls)

    assert [name for name, _, _ in calls] == list(STORE_NAMES)
    assert tuple(item.store for item in result.stores) == STORE_NAMES


def test_forget_returns_the_count_of_each_store():
    calls = []
    counts = {
        "offers": ForgetCount(affected=3, unreadable=1),
        "memory": ForgetCount(affected=2),
        "shortlists": ForgetCount(affected=4),
        "runs": ForgetCount(affected=5, unreadable=2),
        "tailored": ForgetCount(affected=6, unreadable=3),
    }

    result = _run(calls, counts=counts)

    assert [item.count for item in result.stores] == [
        counts["offers"],
        counts["memory"],
        counts["shortlists"],
        counts["runs"],
        counts["tailored"],
    ]
    assert result.failed == ()


def test_forget_failure_in_one_store_does_not_stop_the_others():
    calls = []
    failing = {"memory": SemanticMemoryError("qdrant bloqueado")}

    result = _run(calls, failing=failing)

    assert [name for name, _, _ in calls] == list(STORE_NAMES)
    by_name = {item.store: item for item in result.stores}
    assert by_name["offers"].count == ForgetCount(0)
    assert by_name["runs"].count == ForgetCount(0)
    assert by_name["tailored"].count == ForgetCount(0)
    assert by_name["memory"].count is None
    assert by_name["memory"].error_code == "SEMANTIC_MEMORY_UNAVAILABLE"
    assert "qdrant bloqueado" in by_name["memory"].error_message
    assert result.failed == (by_name["memory"],)


def test_forget_reports_every_failed_store_with_its_code():
    calls = []
    failing = {
        "shortlists": DataStoreError("shortlists", "disco lleno"),
        "runs": DataStoreError("runs", "permiso denegado"),
        "tailored": DataStoreError("tailored", "carpeta bloqueada"),
    }

    result = _run(calls, failing=failing)

    assert [item.store for item in result.failed] == ["shortlists", "runs", "tailored"]
    assert {item.error_code for item in result.failed} == {"DATA_STORE_UNAVAILABLE"}
    assert "carpeta bloqueada" in result.failed[-1].error_message


def test_forget_non_catalog_error_propagates():
    calls = []
    failing = {"runs": RuntimeError("fallo inesperado")}

    with pytest.raises(RuntimeError, match="fallo inesperado"):
        _run(calls, failing=failing)
