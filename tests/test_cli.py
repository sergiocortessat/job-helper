"""Tests del comando de terminal con dobles del entorno y del día."""

import io
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from job_helper import cli
from job_helper.application.daily_result import DailyResult, Discard, ShortlistEntry
from job_helper.application.forget_result import ForgetCount, ForgetResult, StoreForget
from job_helper.application.offer_results import (
    MarkResult,
    OfferSummary,
    RelatedOffer,
    ReopenResult,
    SimilarOffersResult,
)
from job_helper.application.tailor_result import TailorResult
from job_helper.presentation.shortlist_view import (
    checks_markdown,
    discards_markdown,
    error_markdown,
    forget_markdown,
    mark_markdown,
    offers_markdown,
    reopen_markdown,
    shortlist_markdown,
    similar_markdown,
)
from job_helper.presentation.tailor_view import tailor_markdown
from job_helper.shared.errors import (
    DataStoreError,
    ErrorDetail,
    InvalidJobRefError,
    InvalidScoreError,
    OfferTextNotFoundError,
    SemanticMemoryError,
)

ROOT = Path("/proyecto")
RUN_AT = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)
PROBLEMS = ["Falta el fichero de criterios", "Ollama no responde"]


class TerminalOutput(io.StringIO):
    """Salida estándar que se presenta como una terminal."""

    def isatty(self) -> bool:
        return True


def _entry() -> ShortlistEntry:
    return ShortlistEntry(
        job_id="j1",
        title="Python Dev",
        company="Acme",
        url="https://example.test/jobs/1",
        total=8.4,
        scores={"stack": 9.0, "seniority": 8.0},
        reasons={"stack": "encaja con el perfil"},
        position=1,
        search="python",
    )


def _discard() -> Discard:
    return Discard(
        job_id="j2",
        title="Java Dev",
        company="Beta",
        phase="card",
        rule="excluded_titles",
        matched="Java",
    )


def _result(**changes: object) -> DailyResult:
    values: dict[str, object] = {
        "run_at": RUN_AT,
        "min_score": 65.0,
        "top": (_entry(),),
        "discards": (_discard(),),
        "opened": 3,
        "already_seen": 1,
        "duplicates": 0,
        "limits_reached": (),
        "score_errors": (),
        "warnings": (),
        "unopened_by_limit": 0,
    }
    values.update(changes)
    return DailyResult(**values)  # type: ignore[arg-type]


def _install(
    monkeypatch: pytest.MonkeyPatch,
    *,
    problems: list[str] | None = None,
    run_daily: object = None,
) -> dict[str, int]:
    """Sustituye la raíz, la comprobación y el día; devuelve los contadores de llamadas."""
    calls = {"root": 0, "check": 0, "run": 0}

    def fake_root() -> Path:
        calls["root"] += 1
        return ROOT

    def fake_check(root: Path) -> list[str]:
        assert root == ROOT
        calls["check"] += 1
        return list(problems or [])

    def default_run(root: Path) -> DailyResult:
        return _result()

    target = run_daily if run_daily is not None else default_run

    def fake_run(root: Path) -> DailyResult:
        assert root == ROOT
        calls["run"] += 1
        return target(root)  # type: ignore[operator]

    monkeypatch.setattr(cli, "find_project_root", fake_root)
    monkeypatch.setattr(cli, "check_environment", fake_check)
    monkeypatch.setattr(cli, "run_daily", fake_run)
    return calls


def _plain(*blocks: str) -> str:
    return "".join(f"{block}\n\n" for block in blocks)


def test_environment_problems_exit_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def must_not_run(root: Path) -> DailyResult:
        raise AssertionError("run_daily no debe llamarse")

    calls = _install(monkeypatch, problems=PROBLEMS, run_daily=must_not_run)

    assert cli.main([]) == 1

    out = capsys.readouterr().out
    for problem in PROBLEMS:
        assert problem in out
    assert cli.START_NOTICE not in out
    assert calls["run"] == 0


def test_cli_stops_with_run_block(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from job_helper import bootstrap

    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "run-block").write_text(
        '{"signal": "captcha", "date": "2026-12-03T09:30:00+00:00"}', encoding="utf-8"
    )
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)

    def must_not_run(root: Path) -> DailyResult:
        raise AssertionError("run_daily no debe llamarse")

    monkeypatch.setattr(cli, "find_project_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "run_daily", must_not_run)

    assert cli.main([]) == 1

    out = capsys.readouterr().out
    assert "data/run-block" in out
    assert "captcha" in out
    assert cli.START_NOTICE not in out


def test_success_exit_0_in_order(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _result()
    _install(monkeypatch, run_daily=lambda root: result)

    assert cli.main([]) == 0

    out = capsys.readouterr().out
    blocks = [
        checks_markdown([]),
        cli.START_NOTICE,
        shortlist_markdown(result),
        discards_markdown(result),
    ]
    positions = [out.index(block) for block in blocks]
    assert positions == sorted(positions)
    assert "Python Dev" in out
    assert "### Resumen" in out
    assert "Java Dev" in out


def test_empty_top_exit_0(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _result(top=())
    _install(monkeypatch, run_daily=lambda root: result)

    assert cli.main([]) == 0

    out = capsys.readouterr().out
    assert shortlist_markdown(result) in out
    assert discards_markdown(result) in out


def test_job_helper_error_exit_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    error = InvalidScoreError("j1", [ErrorDetail(field="stack", message="fuera de rango")])

    def failing_run(root: Path) -> DailyResult:
        raise error

    _install(monkeypatch, run_daily=failing_run)

    assert cli.main([]) == 1

    captured = capsys.readouterr()
    assert error_markdown(error) in captured.out
    assert "fuera de rango" in captured.out
    assert "Traceback" not in captured.out
    assert "Traceback" not in captured.err


def test_start_notice_before_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: list[str] = []

    def observing_run(root: Path) -> DailyResult:
        seen.append(capsys.readouterr().out)
        return _result()

    _install(monkeypatch, run_daily=observing_run)

    assert cli.main([]) == 0

    assert len(seen) == 1
    assert cli.START_NOTICE in seen[0]


def test_plain_flag_on_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    result = _result()
    _install(monkeypatch, run_daily=lambda root: result)
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)

    code = cli.main(["--plain"])

    assert code == 0
    assert output.getvalue() == _plain(
        checks_markdown([]),
        cli.START_NOTICE,
        shortlist_markdown(result),
        discards_markdown(result),
    )


def test_non_terminal_is_plain(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install(monkeypatch, problems=PROBLEMS)

    assert cli.main([]) == 1

    assert capsys.readouterr().out == _plain(checks_markdown(PROBLEMS))


def test_terminal_renders_markdown(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, problems=PROBLEMS)
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)

    code = cli.main([])

    assert code == 1
    text = output.getvalue()
    assert "**" not in text
    assert "Antes de ejecutar" in text
    for problem in PROBLEMS:
        assert problem in text


def test_unknown_argument_skips_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install(monkeypatch)

    with pytest.raises(SystemExit) as raised:
        cli.main(["--x"])

    assert raised.value.code == 2
    assert calls == {"root": 0, "check": 0, "run": 0}


def test_missing_project_root_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install(monkeypatch)

    def missing_root() -> Path:
        raise FileNotFoundError("pyproject.toml")

    monkeypatch.setattr(cli, "find_project_root", missing_root)

    with pytest.raises(FileNotFoundError):
        cli.main([])

    assert calls["check"] == 0
    assert calls["run"] == 0


def test_unexpected_error_propagates(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken_run(root: Path) -> DailyResult:
        raise RuntimeError("fallo inesperado")

    _install(monkeypatch, run_daily=broken_run)

    with pytest.raises(RuntimeError, match="fallo inesperado"):
        cli.main([])

    assert "fallo inesperado" not in capsys.readouterr().out


MODULE_ENTRY = [sys.executable, "-m", "job_helper"]
SCRIPT_ENTRY = [str(Path(sys.executable).parent / "job-helper")]
ENTRIES = pytest.mark.parametrize("entry", [MODULE_ENTRY, SCRIPT_ENTRY], ids=["module", "script"])


def _run(entry: list[str], *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*entry, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_module_entry_help(tmp_path: Path) -> None:
    completed = _run(MODULE_ENTRY, "--help", cwd=tmp_path)

    assert completed.returncode == 0
    assert "--plain" in completed.stdout


def test_script_entry_help(tmp_path: Path) -> None:
    completed = _run(SCRIPT_ENTRY, "--help", cwd=tmp_path)

    assert completed.returncode == 0
    assert "--plain" in completed.stdout


@ENTRIES
def test_unknown_argument_exit_2(entry: list[str], tmp_path: Path) -> None:
    completed = _run(entry, "--desconocido", cwd=tmp_path)

    assert completed.returncode == 2
    assert completed.stdout == ""
    assert "usage: job-helper" in completed.stderr
    assert "Traceback" not in completed.stderr


# --- Subcomandos `mark` y `list` -------------------------------------------------------------


def _record(**changes: object) -> OfferSummary:
    values: dict[str, object] = {
        "job_id": "123",
        "state": "applied",
        "first_seen": RUN_AT,
        "marked_at": RUN_AT,
        "title": "Python Dev",
        "company": "Acme",
    }
    values.update(changes)
    return OfferSummary(**values)  # type: ignore[arg-type]


def _install_offers(
    monkeypatch: pytest.MonkeyPatch,
    *,
    root: Path = ROOT,
    mark: object = None,
    listing: object = None,
) -> dict[str, list[tuple[object, ...]]]:
    """Sustituye la raíz y el almacén; `check_environment` y `run_daily` fallan si se llaman."""
    calls: dict[str, list[tuple[object, ...]]] = {"mark": [], "reopen": [], "list": []}

    def must_not_call(*args: object) -> None:
        raise AssertionError("no debe llamarse")

    def fake_mark(root_arg: Path, action: str, ref: str) -> object:
        calls["mark"].append((root_arg, action, ref))
        if mark is None:
            return MarkResult(_record(), "updated")
        return mark(root_arg, action, ref)  # type: ignore[operator]

    def fake_reopen(root_arg: Path, ref: str) -> object:
        calls["reopen"].append((root_arg, ref))
        if mark is None:
            return ReopenResult("123", True, True)
        return mark(root_arg, "reopen", ref)  # type: ignore[operator]

    def fake_list(root_arg: Path, state: str | None) -> list[OfferSummary]:
        calls["list"].append((root_arg, state))
        if listing is None:
            return [_record()]
        return listing(root_arg, state)  # type: ignore[operator]

    monkeypatch.setattr(cli, "find_project_root", lambda: root)
    monkeypatch.setattr(cli, "check_environment", must_not_call)
    monkeypatch.setattr(cli, "run_daily", must_not_call)
    monkeypatch.setattr(cli, "mark_offer", fake_mark)
    monkeypatch.setattr(cli, "reopen_offer", fake_reopen)
    monkeypatch.setattr(cli, "list_offers", fake_list)
    return calls


def test_no_arguments_runs_day(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install(monkeypatch)

    assert cli.main([]) == 0

    assert calls == {"root": 1, "check": 1, "run": 1}
    assert cli.START_NOTICE in capsys.readouterr().out


@pytest.mark.parametrize("action", ["applied", "rejected"])
def test_mark_prints_summary_and_skips_environment(
    action: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    record = _record(state=action)
    calls = _install_offers(monkeypatch, mark=lambda root, act, ref: MarkResult(record, "updated"))

    assert cli.main(["mark", action, "123"]) == 0

    assert calls["mark"] == [(ROOT, action, "123")]
    assert capsys.readouterr().out == _plain(mark_markdown(MarkResult(record, "updated")))


def test_mark_and_list_skip_environment_check(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_offers(monkeypatch)

    assert cli.main(["mark", "applied", "123"]) == 0
    assert cli.main(["mark", "reopen", "123"]) == 0
    assert cli.main(["list"]) == 0

    assert len(calls["mark"]) == 1
    assert len(calls["reopen"]) == 1
    assert len(calls["list"]) == 1


def test_mark_accepts_url_as_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://www.linkedin.com/jobs/view/python-dev-4000000001/"
    calls = _install_offers(monkeypatch)

    assert cli.main(["mark", "applied", url]) == 0

    assert calls["mark"] == [(ROOT, "applied", "4000000001")]


def test_reopen_removed_offer(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: ReopenResult("123", True, True))

    assert cli.main(["mark", "reopen", "123"]) == 0

    assert capsys.readouterr().out == _plain(reopen_markdown(ReopenResult("123", True, True)))


def test_reopen_missing_offer_exits_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: ReopenResult("123", False, True))

    assert cli.main(["mark", "reopen", "123"]) == 0

    out = capsys.readouterr().out
    assert out == _plain(reopen_markdown(ReopenResult("123", False, True)))
    assert "no estaba" in out


def test_reopen_missing_offer_with_url_uses_job_id(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: ReopenResult("987", False, True))

    assert cli.main(["mark", "reopen", "https://www.linkedin.com/jobs/view/987/"]) == 0

    assert capsys.readouterr().out == _plain(reopen_markdown(ReopenResult("987", False, True)))


@pytest.mark.parametrize(
    "argv",
    [["mark", "applied", "hola"], ["mark", "rejected", "hola"], ["mark", "reopen", "hola"]],
    ids=["applied", "rejected", "reopen"],
)
def test_mark_invalid_ref_exits_one(
    argv: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_offers(monkeypatch)

    assert cli.main(argv) == 1

    captured = capsys.readouterr()
    assert captured.out == _plain(error_markdown(InvalidJobRefError("hola")))
    assert "INVALID_JOB_REF" in captured.out
    assert "Traceback" not in captured.err
    assert calls["mark"] == []
    assert calls["reopen"] == []


def test_mark_real_invalid_ref_exits_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from job_helper import bootstrap

    monkeypatch.setattr(cli, "find_project_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "check_environment", lambda root: pytest.fail("entorno"))
    monkeypatch.setattr(
        bootstrap.ollama_provider, "check_ollama", lambda url, model: pytest.fail("ollama")
    )

    assert cli.main(["mark", "applied", "https://example.test/nada"]) == 1

    out = capsys.readouterr().out
    assert "INVALID_JOB_REF" in out
    assert "Traceback" not in out


@pytest.mark.parametrize(
    "argv",
    [
        ["mark", "foo", "123"],
        ["mark", "applied"],
        ["mark"],
        ["list", "foo"],
    ],
)
def test_invalid_state_exits_two(argv: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_offers(monkeypatch)

    with pytest.raises(SystemExit) as raised:
        cli.main(argv)

    assert raised.value.code == 2
    assert calls == {"mark": [], "reopen": [], "list": []}


@pytest.mark.parametrize("state", [None, "discarded", "scored", "applied", "rejected", "seen"])
def test_list_passes_state_filter(state: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_offers(monkeypatch)

    assert cli.main(["list"] if state is None else ["list", state]) == 0

    assert calls["list"] == [(ROOT, state)]


def test_list_prints_table(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    records = [_record(), _record(job_id="456", title="Go Dev", state="rejected")]
    _install_offers(monkeypatch, listing=lambda root, state: records)

    assert cli.main(["list"]) == 0

    assert capsys.readouterr().out == _plain(offers_markdown(records))


def test_list_empty_exits_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, listing=lambda root, state: [])

    assert cli.main(["list", "applied"]) == 0

    assert capsys.readouterr().out == _plain(offers_markdown([]))


@pytest.mark.parametrize("argv", [["mark", "applied", "123"], ["mark", "reopen", "123"], ["list"]])
def test_plain_flag_in_subcommands_on_terminal(
    argv: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_offers(
        monkeypatch,
        mark=lambda root, act, ref: (
            MarkResult(_record(), "updated") if act != "reopen" else ReopenResult("123", True, True)
        ),
    )
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)

    assert cli.main([*argv, "--plain"]) == 0

    text = output.getvalue()
    assert text.endswith("\n\n")
    assert "123" in text
    assert "─" not in text and "┃" not in text


def test_plain_flag_before_subcommand(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_offers(monkeypatch)
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)

    assert cli.main(["--plain", "list"]) == 0

    assert output.getvalue() == _plain(offers_markdown([_record()]))


def test_subcommands_render_on_terminal_without_plain(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_offers(monkeypatch)
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)

    assert cli.main(["mark", "applied", "123"]) == 0

    assert "**" not in output.getvalue()
    assert "123" in output.getvalue()


def test_mark_and_list_with_real_store(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from job_helper import bootstrap

    (tmp_path / "data").mkdir()
    monkeypatch.setattr(cli, "find_project_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "check_environment", lambda root: pytest.fail("entorno"))
    monkeypatch.setattr(
        bootstrap.ollama_provider, "check_ollama", lambda url, model: pytest.fail("ollama")
    )

    assert cli.main(["mark", "applied", "https://www.linkedin.com/jobs/view/java-77/"]) == 0
    capsys.readouterr()
    assert cli.main(["list", "applied"]) == 0
    assert "77" in capsys.readouterr().out
    assert cli.main(["mark", "reopen", "77"]) == 0
    capsys.readouterr()
    assert cli.main(["mark", "reopen", "77"]) == 0
    assert "no estaba" in capsys.readouterr().out
    assert (tmp_path / "data" / "offer-state.sqlite").is_file()


@ENTRIES
def test_subcommand_invalid_choice_exit_2(entry: list[str], tmp_path: Path) -> None:
    completed = _run(entry, "mark", "foo", "123", cwd=tmp_path)

    assert completed.returncode == 2
    assert completed.stdout == ""
    assert "invalid choice" in completed.stderr
    assert "Traceback" not in completed.stderr


@pytest.mark.parametrize(
    ("memory", "expected"),
    [
        ("updated", None),
        ("missing", "no estaba en la memoria"),
        ("unavailable", "Memoria no actualizada"),
    ],
)
def test_mark_memory_outcome_text_and_exit_zero(
    memory: str,
    expected: str | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = MarkResult(_record(), memory)  # type: ignore[arg-type]
    _install_offers(monkeypatch, mark=lambda root, act, ref: result)

    assert cli.main(["mark", "applied", "123"]) == 0

    out = capsys.readouterr().out
    assert out == _plain(mark_markdown(result))
    if expected is None:
        assert "memoria" not in out.lower()
    else:
        assert expected in out


def test_mark_applied_updates_memory(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: MarkResult(_record(), "updated"))

    assert cli.main(["mark", "applied", "123"]) == 0

    out = capsys.readouterr().out
    assert "marcada como applied" in out
    assert "memoria" not in out.lower()


def test_mark_missing_in_memory_warns(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: MarkResult(_record(), "missing"))

    assert cli.main(["mark", "rejected", "123"]) == 0

    assert "La oferta no estaba en la memoria" in capsys.readouterr().out


def test_mark_memory_failure_exit_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: MarkResult(_record(), "unavailable"))

    assert cli.main(["mark", "applied", "123"]) == 0

    assert "Memoria no actualizada" in capsys.readouterr().out


def test_reopen_memory_failure_exit_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_offers(monkeypatch, mark=lambda root, act, ref: ReopenResult("123", True, False))

    assert cli.main(["mark", "reopen", "123"]) == 0

    out = capsys.readouterr().out
    assert "reabierta" in out
    assert "Memoria no actualizada" in out


# --- Subcomando `similar` ---------------------------------------------------------------------


def _related(*, with_rows: bool = True) -> SimilarOffersResult:
    offers = (RelatedOffer("2", "Dos", "Beta", "applied", 0.5),) if with_rows else ()
    return SimilarOffersResult("1", offers, 0.7)


def _install_similar(
    monkeypatch: pytest.MonkeyPatch, *, result: object = None, error: Exception | None = None
) -> list[tuple[Path, str, int]]:
    """Sustituye la raíz y `similar_offers`; el chequeo de entorno y el día fallan si se llaman."""
    calls: list[tuple[Path, str, int]] = []

    def must_not_call(*args: object) -> None:
        raise AssertionError("no debe llamarse")

    def fake_similar(root_arg: Path, ref: str, limit: int) -> object:
        calls.append((root_arg, ref, limit))
        if error is not None:
            raise error
        return result if result is not None else _related()

    monkeypatch.setattr(cli, "find_project_root", lambda: ROOT)
    monkeypatch.setattr(cli, "check_environment", must_not_call)
    monkeypatch.setattr(cli, "run_daily", must_not_call)
    monkeypatch.setattr(cli, "similar_offers", fake_similar)
    return calls


def test_similar_prints_table_and_threshold(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_similar(monkeypatch)

    assert cli.main(["similar", "1"]) == 0

    assert calls == [(ROOT, "1", 10)]
    out = capsys.readouterr().out
    assert out == _plain(similar_markdown(_related()))
    assert "| Parecido | ID | Título | Empresa | Estado | URL |" in out
    assert "Umbral de «Parecida a»: 0,7" in out


def test_similar_limit_default_and_value(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_similar(monkeypatch)

    assert cli.main(["similar", "1"]) == 0
    assert cli.main(["similar", "1", "--limit", "1"]) == 0
    assert cli.main(["similar", "1", "--limit", "50"]) == 0
    assert cli.main(["similar", "1", "--limit", "25"]) == 0

    assert [limit for _, _, limit in calls] == [10, 1, 50, 25]


@pytest.mark.parametrize("value", ["0", "51", "-3", "abc", "2.5"])
def test_similar_limit_out_of_range_exits_2(
    value: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_similar(monkeypatch)

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["similar", "1", "--limit", value])

    assert exit_info.value.code == 2
    assert calls == []
    assert "--limit" in capsys.readouterr().err


def test_similar_missing_offer_exits_0(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = SimilarOffersResult("77", None, 0.7)
    _install_similar(monkeypatch, result=result)

    assert cli.main(["similar", "77"]) == 0

    out = capsys.readouterr().out
    assert out == _plain(similar_markdown(result))
    assert "no está en la memoria" in out


def test_similar_no_other_offers_exits_0(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _related(with_rows=False)
    _install_similar(monkeypatch, result=result)

    assert cli.main(["similar", "1"]) == 0

    assert capsys.readouterr().out == _plain(similar_markdown(result))


def test_similar_invalid_ref_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_similar(monkeypatch)

    assert cli.main(["similar", "no-es-oferta"]) == 1

    out = capsys.readouterr().out
    assert out == _plain(error_markdown(InvalidJobRefError("no-es-oferta")))
    assert "INVALID_JOB_REF" in out
    assert calls == []


def test_similar_memory_unavailable_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    error = SemanticMemoryError("caída")
    _install_similar(monkeypatch, error=error)

    assert cli.main(["similar", "1"]) == 1

    out = capsys.readouterr().out
    assert out == _plain(error_markdown(error))
    assert "SEMANTIC_MEMORY_UNAVAILABLE" in out


def test_similar_accepts_plain_and_limit_in_any_position(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_similar(monkeypatch)

    assert cli.main(["similar", "--limit", "3", "--plain", "1"]) == 0
    assert cli.main(["similar", "1", "--plain", "--limit", "4"]) == 0

    assert [(ref, limit) for _, ref, limit in calls] == [("1", 3), ("1", 4)]
    assert "## Parecidas a 1" in capsys.readouterr().out


def test_similar_accepts_url_as_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://www.linkedin.com/jobs/view/4300000001/"
    calls = _install_similar(monkeypatch)

    assert cli.main(["similar", url]) == 0

    assert calls == [(ROOT, "4300000001", 10)]


# --- Subcomando `tailor` ---------------------------------------------------------------------

TAILOR_DATE = date(2026, 12, 9)
TAILOR_URL = "https://www.linkedin.com/jobs/view/4300000001/"


def _tailor_result(**changes: object) -> TailorResult:
    values: dict[str, object] = {
        "files": ("data/tailored/2026-12-09-42.tex",),
        "generated_on": TAILOR_DATE,
        "tracing_disabled": True,
    }
    values.update(changes)
    return TailorResult(**values)  # type: ignore[arg-type]


TAILOR_EXPECTED = _plain(tailor_markdown(_tailor_result()))


def _install_tailor(
    monkeypatch: pytest.MonkeyPatch,
    *,
    result: TailorResult | None = None,
    error: Exception | None = None,
) -> list[tuple[Path, str, bool, bool, bool]]:
    """Sustituye la raíz y `run_tailor`; el entorno y el día fallan si se llaman."""
    calls: list[tuple[Path, str, bool, bool, bool]] = []

    def must_not_call(*args: object) -> None:
        raise AssertionError("no debe llamarse")

    def fake_tailor(
        root_arg: Path, job_id: str, *, letter: bool, force: bool, letter_only: bool = False
    ) -> TailorResult:
        calls.append((root_arg, job_id, letter, force, letter_only))
        if error is not None:
            raise error
        return result if result is not None else _tailor_result()

    monkeypatch.setattr(cli, "find_project_root", lambda: ROOT)
    monkeypatch.setattr(cli, "check_environment", must_not_call)
    monkeypatch.setattr(cli, "run_daily", must_not_call)
    monkeypatch.setattr(cli, "run_tailor", fake_tailor)
    return calls


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["tailor", "42"], (ROOT, "42", False, False, False)),
        (["tailor", "42", "--letter"], (ROOT, "42", True, False, False)),
        (["tailor", "42", "--force"], (ROOT, "42", False, True, False)),
        (["tailor", "--force", "--letter", "42"], (ROOT, "42", True, True, False)),
    ],
)
def test_tailor_dispatches_ref_and_flags(
    argv: list[str],
    expected: tuple[Path, str, bool, bool, bool],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls = _install_tailor(monkeypatch)

    assert cli.main(argv) == 0

    assert calls == [expected]
    assert capsys.readouterr().out == TAILOR_EXPECTED


def test_tailor_accepts_url_as_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_tailor(monkeypatch)

    assert cli.main(["tailor", TAILOR_URL]) == 0

    assert calls == [(ROOT, "4300000001", False, False, False)]


def test_tailor_passes_letter_flag(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _tailor_result(
        files=("data/tailored/2026-12-09-42.tex", "data/tailored/2026-12-09-42.md")
    )
    calls = _install_tailor(monkeypatch, result=result)

    assert cli.main(["tailor", "42", "--letter"]) == 0

    assert calls == [(ROOT, "42", True, False, False)]
    out = capsys.readouterr().out
    assert out == _plain(tailor_markdown(result))
    assert "data/tailored/2026-12-09-42.md" in out


def test_tailor_dispatches_letter_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _tailor_result(files=("data/tailored/2026-12-09-42.md",))
    calls = _install_tailor(monkeypatch, result=result)

    assert cli.main(["tailor", "42", "--letter-only"]) == 0

    assert calls == [(ROOT, "42", False, False, True)]
    out = capsys.readouterr().out
    assert out == _plain(tailor_markdown(result))
    assert "data/tailored/2026-12-09-42.md" in out
    assert "data/tailored/2026-12-09-42.tex" not in out


def test_tailor_rejects_letter_and_letter_only_together(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_tailor(monkeypatch)

    with pytest.raises(SystemExit) as raised:
        cli.main(["tailor", "42", "--letter", "--letter-only"])

    assert raised.value.code == 2
    assert calls == []
    err = capsys.readouterr().err
    assert "usage: job-helper" in err
    assert "--letter y --letter-only no pueden ir juntos" in err
    assert "Traceback" not in err


def test_tailor_skips_environment_check(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_tailor(monkeypatch)
    checks = []
    monkeypatch.setattr(cli, "check_environment", lambda root: checks.append(root))

    assert cli.main(["tailor", "42"]) == 0
    assert cli.main(["tailor", "42", "--letter", "--force"]) == 0

    assert checks == []
    assert len(calls) == 2


@pytest.mark.parametrize(
    "error", [OfferTextNotFoundError("42"), DataStoreError("tailored", "disco")]
)
def test_tailor_error_exits_one(
    error: Exception, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_tailor(monkeypatch, error=error)

    assert cli.main(["tailor", "42", "--letter"]) == 1

    captured = capsys.readouterr()
    assert captured.out == _plain(error_markdown(error))  # type: ignore[arg-type]
    assert error.code in captured.out  # type: ignore[attr-defined]
    assert "Traceback" not in captured.err


def test_tailor_invalid_ref_exits_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_tailor(monkeypatch)

    assert cli.main(["tailor", "hola"]) == 1

    captured = capsys.readouterr()
    assert captured.out == _plain(error_markdown(InvalidJobRefError("hola")))
    assert "INVALID_JOB_REF" in captured.out
    assert calls == []


@pytest.mark.parametrize("argv", [["tailor", "42", "--x"], ["tailor"], ["tailor", "--nada"]])
def test_tailor_unknown_argument_exits_2(
    argv: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_tailor(monkeypatch)

    with pytest.raises(SystemExit) as raised:
        cli.main(argv)

    assert raised.value.code == 2
    assert calls == []
    assert "usage: job-helper" in capsys.readouterr().err


def test_tailor_plain_before_and_after(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_tailor(monkeypatch)

    for argv in (["--plain", "tailor", "42"], ["tailor", "42", "--plain"]):
        output = TerminalOutput()
        monkeypatch.setattr(sys, "stdout", output)

        assert cli.main(argv) == 0

        assert output.getvalue() == TAILOR_EXPECTED


def test_tailor_terminal_renders_markdown_without_plain(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_tailor(monkeypatch)
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)

    assert cli.main(["tailor", "42"]) == 0

    text = output.getvalue()
    assert "**" not in text
    assert "Documentos adaptados" in text
    assert "LANGSMITH_TRACING=false" in text


def test_tailor_help_lists_flags(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.build_parser().parse_args(["tailor", "--help"])

    assert raised.value.code == 0
    out = capsys.readouterr().out
    assert "--plain" in out
    assert "--letter" in out
    assert "--letter-only" in out
    assert "--force" in out


# --- `--plain` y despacho de `mark` ----------------------------------------------------------

REOPEN_URL = "https://www.linkedin.com/jobs/view/987/"
MARK_EXPECTED = _plain(mark_markdown(MarkResult(_record(), "updated")))
REOPEN_EXPECTED = _plain(reopen_markdown(ReopenResult("123", True, True)))
LIST_EXPECTED = _plain(offers_markdown([_record()]))
SIMILAR_EXPECTED = _plain(similar_markdown(_related()))
SUBCOMMANDS = [
    (["mark", "applied", "123"], MARK_EXPECTED),
    (["mark", "reopen", "123"], REOPEN_EXPECTED),
    (["list"], LIST_EXPECTED),
    (["similar", "1"], SIMILAR_EXPECTED),
    (["tailor", "42"], TAILOR_EXPECTED),
]


def _install_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sustituye los dobles de `mark`, `list`, `similar` y `tailor`."""
    _install_offers(
        monkeypatch,
        mark=lambda root, act, ref: (
            MarkResult(_record(), "updated") if act != "reopen" else ReopenResult("123", True, True)
        ),
    )
    _install_similar(monkeypatch)
    _install_tailor(monkeypatch)


def _terminal_run(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> tuple[int, str]:
    output = TerminalOutput()
    monkeypatch.setattr(sys, "stdout", output)
    code = cli.main(argv)
    return code, output.getvalue()


def test_mark_dispatches_reopen_to_reopen_offer_and_others_to_mark_offer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _install_offers(monkeypatch)

    assert cli.main(["mark", "reopen", REOPEN_URL]) == 0
    assert calls["reopen"] == [(ROOT, "987")]
    assert calls["mark"] == []

    assert cli.main(["mark", "rejected", "123"]) == 0
    assert calls["mark"] == [(ROOT, "rejected", "123")]
    assert len(calls["reopen"]) == 1


@pytest.mark.parametrize(("argv", "expected"), SUBCOMMANDS)
def test_plain_before_and_after_subcommand_print_same_plain_text(
    argv: list[str], expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_all(monkeypatch)

    before_code, before = _terminal_run(monkeypatch, ["--plain", *argv])
    after_code, after = _terminal_run(monkeypatch, [*argv, "--plain"])

    assert before_code == after_code == 0
    assert before == after == expected


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--plain", "--plain", "list"], LIST_EXPECTED),
        (["--plain", "list", "--plain"], LIST_EXPECTED),
        (["list", "--plain", "--plain"], LIST_EXPECTED),
        (["--plain", "mark", "reopen", "123", "--plain"], REOPEN_EXPECTED),
    ],
)
def test_repeated_plain_counts_once(
    argv: list[str], expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_all(monkeypatch)

    code, text = _terminal_run(monkeypatch, argv)

    assert code == 0
    assert text == expected


@pytest.mark.parametrize(("argv", "expected"), SUBCOMMANDS)
def test_subcommand_without_plain_on_pipe_is_plain(
    argv: list[str],
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _install_all(monkeypatch)

    assert cli.main(argv) == 0

    assert capsys.readouterr().out == expected


@pytest.mark.parametrize(
    "argv",
    [
        ["--help"],
        ["mark", "--help"],
        ["list", "--help"],
        ["similar", "--help"],
        ["forget", "--help"],
        ["tailor", "--help"],
    ],
)
def test_help_of_each_command_mentions_plain(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.build_parser().parse_args(argv)

    assert raised.value.code == 0
    assert "--plain" in capsys.readouterr().out


# --- forget ---

FORGET_CUTOFF = datetime(2025, 12, 8, 9, 0, tzinfo=UTC)


def _forget_result(*, dry_run: bool = False, failed: bool = False) -> ForgetResult:
    if failed:
        runs = StoreForget("runs", None, "DATA_STORE_UNAVAILABLE", "OSError: disco lleno")
    else:
        runs = StoreForget("runs", ForgetCount(affected=4))
    stores = (
        StoreForget("offers", ForgetCount(affected=3)),
        StoreForget("memory", ForgetCount(affected=2, unreadable=1)),
        StoreForget("shortlists", ForgetCount(affected=1)),
        runs,
    )
    return ForgetResult(FORGET_CUTOFF, dry_run, stores)


def _install_forget(
    monkeypatch: pytest.MonkeyPatch,
    *,
    result: ForgetResult | None = None,
    error: Exception | None = None,
) -> list[tuple[Path, bool]]:
    """Sustituye la raíz y `forget_old_data`; el chequeo de entorno y el día fallan si se llaman."""
    calls: list[tuple[Path, bool]] = []

    def must_not_call(*args: object) -> None:
        raise AssertionError("no debe llamarse")

    def fake_forget(root_arg: Path, *, dry_run: bool = False) -> ForgetResult:
        calls.append((root_arg, dry_run))
        if error is not None:
            raise error
        return result if result is not None else _forget_result(dry_run=dry_run)

    monkeypatch.setattr(cli, "find_project_root", lambda: ROOT)
    monkeypatch.setattr(cli, "check_environment", must_not_call)
    monkeypatch.setattr(cli, "run_daily", must_not_call)
    monkeypatch.setattr(cli, "forget_old_data", fake_forget)
    return calls


def test_forget_exits_0_and_shows_the_result(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _forget_result()
    calls = _install_forget(monkeypatch, result=result)

    assert cli.main(["forget"]) == 0

    assert calls == [(ROOT, False)]
    assert capsys.readouterr().out == _plain(forget_markdown(result))


def test_forget_passes_dry_run_to_bootstrap(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_forget(monkeypatch)

    assert cli.main(["forget", "--dry-run"]) == 0
    assert cli.main(["forget"]) == 0

    assert calls == [(ROOT, True), (ROOT, False)]


def test_forget_dry_run_shows_simulation_title(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_forget(monkeypatch)

    assert cli.main(["forget", "--dry-run"]) == 0

    assert "## Simulación: se olvidaría lo anterior a 2025-12-08" in capsys.readouterr().out


def test_forget_plain_works_before_and_after_the_subcommand(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _forget_result()
    _install_forget(monkeypatch, result=result)
    expected = _plain(forget_markdown(result))

    for argv in (["--plain", "forget"], ["forget", "--plain"]):
        output = TerminalOutput()
        monkeypatch.setattr(sys, "stdout", output)

        assert cli.main(argv) == 0

        assert output.getvalue() == expected
        assert "**" not in output.getvalue()


def test_forget_exits_1_when_a_store_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _forget_result(failed=True)
    _install_forget(monkeypatch, result=result)

    assert cli.main(["forget"]) == 1

    out = capsys.readouterr().out
    assert "DATA_STORE_UNAVAILABLE" in out
    assert "| 3 |" in out
    assert out == _plain(forget_markdown(result))


def test_forget_job_helper_error_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_forget(monkeypatch, error=DataStoreError("offers", "OperationalError: bloqueado"))

    assert cli.main(["forget"]) == 1

    out = capsys.readouterr().out
    assert "DATA_STORE_UNAVAILABLE" in out
    assert "Traceback" not in out


def test_forget_unknown_argument_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_forget(monkeypatch)

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["forget", "--keep-days", "30"])

    assert exit_info.value.code == 2
    assert calls == []
    assert "--keep-days" in capsys.readouterr().err
