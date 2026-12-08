"""Tests de los ficheros de la ejecución: bloqueo del día y registro."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_helper.application.daily_result import TopPosition
from job_helper.application.forget_result import ForgetCount
from job_helper.application.run_record import RunRecord
from job_helper.infrastructure.run_files import FileRunBlock, JsonlRunLog, RunBlockInfo
from job_helper.shared.errors import DataStoreError

AT = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)
CUTOFF = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)


def _line(started_at: str, **extra: object) -> str:
    return json.dumps({"started_at": started_at, **extra}, ensure_ascii=False) + "\n"


def _record(**changes: object) -> RunRecord:
    values: dict[str, object] = {
        "started_at": AT,
        "finished_at": datetime(2026, 12, 3, 9, 45, tzinfo=UTC),
        "pages": ("https://www.linkedin.com/jobs/search/",),
        "limits": {"max_jobs_opened": 5},
        "limits_reached": ("max_jobs_opened",),
        "signal": None,
        "outcome": "completed",
        "error_code": None,
        "unopened_by_limit": 2,
        "top": (TopPosition(job_id="j1", position=3, search="python"),),
    }
    values.update(changes)
    return RunRecord(**values)  # type: ignore[arg-type]


def test_run_block_read_without_file_is_none(tmp_path: Path) -> None:
    assert FileRunBlock(tmp_path / "data" / "run-block").read() is None


def test_run_block_writes_and_reads_signal_and_date(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    block = FileRunBlock(path)

    block.block("captcha", AT)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "signal": "captcha",
        "date": AT.isoformat(),
    }
    assert block.read() == RunBlockInfo(signal="captcha", date=AT.isoformat())


def test_run_block_unreadable_file_blocks_with_empty_fields(tmp_path: Path) -> None:
    path = tmp_path / "run-block"
    path.write_text("{no es json", encoding="utf-8")

    assert FileRunBlock(path).read() == RunBlockInfo(signal=None, date=None)


def test_run_block_file_without_keys_blocks_with_empty_fields(tmp_path: Path) -> None:
    path = tmp_path / "run-block"
    for content in ("{}", "[]", '{"signal": 3, "date": null}'):
        path.write_text(content, encoding="utf-8")
        assert FileRunBlock(path).read() == RunBlockInfo(signal=None, date=None)


def test_jsonl_run_log_appends_lines(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    log = JsonlRunLog(path)

    log.append(_record())
    log.append(
        _record(
            outcome="blocked",
            signal="captcha",
            unopened_by_limit=None,
            limits_reached=(),
            top=(),
        )
    )

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first, second = (json.loads(line) for line in lines)
    assert first == {
        "started_at": AT.isoformat(),
        "finished_at": datetime(2026, 12, 3, 9, 45, tzinfo=UTC).isoformat(),
        "pages": ["https://www.linkedin.com/jobs/search/"],
        "limits": {"max_jobs_opened": 5},
        "limits_reached": ["max_jobs_opened"],
        "signal": None,
        "outcome": "completed",
        "error_code": None,
        "unopened_by_limit": 2,
        "top": [{"job_id": "j1", "position": 3, "search": "python"}],
    }
    assert second["outcome"] == "blocked"
    assert second["signal"] == "captcha"
    assert second["unopened_by_limit"] is None
    assert second["top"] == []


def test_jsonl_run_log_keeps_non_ascii_text(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"

    JsonlRunLog(path).append(_record(top=(TopPosition("j1", 1, "desarrollador señor"),)))

    assert "desarrollador señor" in path.read_text(encoding="utf-8")


OLD = "2026-10-20T09:00:00+00:00"
EXACT_CUTOFF = "2026-11-01T09:00:00+00:00"
RECENT = "2026-12-02T09:00:00+00:00"


def _write_lines(path: Path, lines: list[str]) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "".join(lines).encode("utf-8")
    path.write_bytes(content)
    return content


def test_run_log_forget_before_keeps_recent_lines(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    _write_lines(path, [_line(OLD), _line(EXACT_CUTOFF), _line(RECENT)])
    kept = (_line(EXACT_CUTOFF) + _line(RECENT)).encode("utf-8")

    result = JsonlRunLog(path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=1)
    assert path.read_bytes() == kept
    assert JsonlRunLog(path).forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=0)


def test_run_log_forget_before_keeps_and_counts_unreadable_lines(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    unreadable = ["{roto\n", "[1, 2]\n", '{"outcome": "x"}\n', _line("no es fecha")]
    _write_lines(path, [_line(OLD), *unreadable, _line(RECENT)])
    kept = "".join(unreadable + [_line(RECENT)]).encode("utf-8")

    result = JsonlRunLog(path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=1, unreadable=4)
    assert path.read_bytes() == kept


def test_run_log_forget_before_dry_run_does_not_touch_the_file(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    original = _write_lines(path, [_line(OLD), "{roto\n", _line(RECENT)])
    log = JsonlRunLog(path)

    dry = log.forget_before(CUTOFF, dry_run=True)

    assert dry == ForgetCount(affected=1, unreadable=1)
    assert path.read_bytes() == original
    assert not (tmp_path / "data" / "runs.jsonl.tmp").exists()
    assert log.forget_before(CUTOFF, dry_run=False) == dry


def test_run_log_forget_before_missing_file_is_zero(tmp_path: Path) -> None:
    result = JsonlRunLog(tmp_path / "data" / "runs.jsonl").forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=0)


def test_run_log_forget_before_replace_failure_keeps_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    original = _write_lines(path, [_line(OLD), _line(RECENT)])

    def refuse(src, dst):
        raise OSError("disco lleno")

    monkeypatch.setattr(os, "replace", refuse)

    with pytest.raises(DataStoreError) as error:
        JsonlRunLog(path).forget_before(CUTOFF, dry_run=False)

    assert error.value.code == "DATA_STORE_UNAVAILABLE"
    assert error.value.store == "runs"
    assert path.read_bytes() == original
    assert not (tmp_path / "data" / "runs.jsonl.tmp").exists()
