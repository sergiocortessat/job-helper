"""Tests de los ficheros de la ejecución: bloqueo del día y registro."""

import json
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.daily_result import TopPosition
from job_helper.application.run_record import RunRecord
from job_helper.infrastructure.run_files import FileRunBlock, JsonlRunLog, RunBlockInfo

AT = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)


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
