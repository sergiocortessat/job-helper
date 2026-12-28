import json
import os
import shutil
import threading
import warnings
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import get_args

import pytest

from job_helper import bootstrap
from job_helper.application import forget_old_data as forget_use_case
from job_helper.application.daily_result import DailyResult, SearchResult
from job_helper.application.forget_result import ForgetCount
from job_helper.application.offer_results import MarkResult, ReopenResult
from job_helper.application.tailor_result import TailorResult
from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.models import JobPosting, OfferState
from job_helper.infrastructure import provider_registry
from job_helper.infrastructure.model_scorer import ScoreResponse
from job_helper.infrastructure.model_tailor import CvResponse, LetterResponse
from job_helper.infrastructure.tailored_files import FileTailoredDocuments
from job_helper.shared.errors import (
    BrowserUnavailableError,
    ConfigNotFoundError,
    InvalidCriteriaError,
    LimitReachedError,
    LoginRequiredError,
    OfferTextNotFoundError,
    RunBlockedError,
    ScorerUnavailableError,
    UnknownModelProviderError,
)

ROOT = Path(__file__).resolve().parents[1]
FAKE_KEY = "lsv2_clave_falsa_de_prueba"
ENV_VARS = (
    "MODEL_PROVIDER",
    "OLLAMA_BASE_URL",
    "OLLAMA_MODEL",
    "CHROME_CDP_URL",
    "LANGSMITH_TRACING",
    "LANGSMITH_API_KEY",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def make_project(tmp_path: Path, *, profile: bool = True, criteria: bool = True) -> Path:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    config = tmp_path / "config"
    config.mkdir()
    if criteria:
        shutil.copy(ROOT / "templates" / "criteria.example.yaml", config / "criteria.yaml")
    if profile:
        shutil.copy(ROOT / "templates" / "profile.example.md", config / "profile.md")
    return tmp_path


# --- configure_tracing ---


@pytest.mark.parametrize("key", [None, "", "   ", bootstrap.TRACING_PLACEHOLDER])
def test_tracing_disabled_without_key(key):
    environ = {"LANGSMITH_TRACING": "true"}
    if key is not None:
        environ["LANGSMITH_API_KEY"] = key
    notice = bootstrap.configure_tracing(environ)
    assert environ["LANGSMITH_TRACING"] == "false"
    assert notice is not None
    assert "LANGSMITH_API_KEY" in notice
    if key:
        assert key not in notice


@pytest.mark.parametrize(
    "environ",
    [
        {"LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": FAKE_KEY},
        {"LANGSMITH_TRACING": "false"},
        {"LANGSMITH_TRACING": "false", "LANGSMITH_API_KEY": bootstrap.TRACING_PLACEHOLDER},
        {},
    ],
)
def test_tracing_unchanged(environ):
    before = dict(environ)
    assert bootstrap.configure_tracing(environ) is None
    assert environ == before


# --- load_settings ---


def test_load_settings_defaults(tmp_path):
    settings = bootstrap.load_settings(tmp_path)
    assert settings == bootstrap.Settings(
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen3.5:9b",
        chrome_cdp_url="http://127.0.0.1:9222",
    )


def test_load_settings(tmp_path):
    (tmp_path / ".env").write_text(
        "OLLAMA_MODEL=modelo-del-env\nCHROME_CDP_URL=http://127.0.0.1:1111\n",
        encoding="utf-8",
    )
    os.environ["CHROME_CDP_URL"] = "http://127.0.0.1:2222"  # restaurado por clean_env
    settings = bootstrap.load_settings(tmp_path)
    assert settings.ollama_model == "modelo-del-env"
    assert settings.chrome_cdp_url == "http://127.0.0.1:2222"
    assert settings.ollama_base_url == "http://127.0.0.1:11434"


# --- find_project_root ---


def test_find_project_root(tmp_path):
    make_project(tmp_path)
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert bootstrap.find_project_root(nested) == tmp_path.resolve()


def test_find_project_root_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "is_file", lambda self: False)
    with pytest.raises(FileNotFoundError) as info:
        bootstrap.find_project_root(tmp_path)
    assert str(tmp_path.resolve()) in str(info.value)


# --- check_environment ---


def test_check_environment(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        bootstrap.ollama_provider, "check_ollama", lambda url, model: calls.append((url, model))
    )
    root = make_project(tmp_path)
    assert bootstrap.check_environment(root) == []
    assert calls == [
        ("http://127.0.0.1:11434", "qwen3.5:9b"),
        ("http://127.0.0.1:11434", "nomic-embed-text"),
    ]


def test_check_environment_reports_missing_embedding_model(tmp_path, monkeypatch):
    def only_chat_model(url, model):
        if model == "nomic-embed-text":
            return "el modelo no está descargado"
        return None

    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", only_chat_model)
    problems = bootstrap.check_environment(make_project(tmp_path))
    assert problems == [
        "No se pudo comprobar el modelo de embeddings nomic-embed-text "
        "en http://127.0.0.1:11434: el modelo no está descargado"
    ]


def test_check_environment_reports_missing_scoring_model_text(tmp_path, monkeypatch):
    def only_scoring_model(url, model):
        if model == "qwen3.5:9b":
            return "el modelo no está descargado"
        return None

    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", only_scoring_model)
    problems = bootstrap.check_environment(make_project(tmp_path))
    assert len(problems) == 1
    url = "http://127.0.0.1:11434"
    expected = f"No se pudo puntuar con qwen3.5:9b en {url}: el modelo no está descargado"
    assert problems[0].splitlines()[0] == expected
    assert problems == [
        str(
            ScorerUnavailableError(
                "http://127.0.0.1:11434", "qwen3.5:9b", "el modelo no está descargado"
            )
        )
    ]


def test_check_environment_both_models_down_reports_scoring_first(tmp_path, monkeypatch):
    def down(url, model):
        return "Ollama no responde: sin conexión"

    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", down)
    problems = bootstrap.check_environment(make_project(tmp_path))
    assert len(problems) == 2
    assert problems[0].splitlines()[0] == (
        "No se pudo puntuar con qwen3.5:9b en http://127.0.0.1:11434: "
        "Ollama no responde: sin conexión"
    )
    assert problems[1] == (
        "No se pudo comprobar el modelo de embeddings nomic-embed-text "
        "en http://127.0.0.1:11434: Ollama no responde: sin conexión"
    )


def test_check_environment_reports_problems(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)
    root = make_project(tmp_path, profile=False)
    (root / "config" / "criteria.yaml").write_text("no: valido\n", encoding="utf-8")
    problems = bootstrap.check_environment(root)
    assert any("profile.md" in item for item in problems)
    assert any("criteria.yaml" in item for item in problems)
    assert len(problems) == 2


def test_check_environment_missing_files_and_ollama_down(tmp_path, monkeypatch):
    def down(url, model):
        return "Ollama no responde: sin conexión"

    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", down)
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    problems = bootstrap.check_environment(tmp_path)
    assert len(problems) == 4
    assert problems[0] == "Falta config/profile.md."
    assert problems[1] == "Falta config/criteria.yaml."
    assert problems[2].splitlines()[0] == (
        "No se pudo puntuar con qwen3.5:9b en http://127.0.0.1:11434: "
        "Ollama no responde: sin conexión"
    )
    assert problems[3] == (
        "No se pudo comprobar el modelo de embeddings nomic-embed-text "
        "en http://127.0.0.1:11434: Ollama no responde: sin conexión"
    )


def _write_run_block(root: Path, content: str) -> Path:
    path = root / "data" / "run-block"
    path.parent.mkdir(exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_check_environment_fails_with_run_block(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)
    root = make_project(tmp_path)
    _write_run_block(root, '{"signal": "captcha", "date": "2026-12-03T09:30:00+00:00"}')
    problems = bootstrap.check_environment(root)
    assert len(problems) == 1
    assert "data/run-block" in problems[0]
    assert "captcha" in problems[0]
    assert "2026-12-03T09:30:00+00:00" in problems[0]
    assert "borra" in problems[0]


def test_check_environment_fails_with_unreadable_run_block(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)
    root = make_project(tmp_path)
    _write_run_block(root, "{no es json")
    problems = bootstrap.check_environment(root)
    assert len(problems) == 1
    assert "data/run-block" in problems[0]
    assert "Señal" not in problems[0]
    assert "Fecha" not in problems[0]


def test_check_environment_passes_after_run_block_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)
    root = make_project(tmp_path)
    path = _write_run_block(root, '{"signal": "captcha", "date": "2026-12-03"}')
    assert bootstrap.check_environment(root) != []
    path.unlink()
    assert bootstrap.check_environment(root) == []


# --- run_in_worker ---


def test_run_in_worker():
    caller = threading.get_ident()
    seen = []

    def work():
        seen.append(threading.get_ident())
        return "ok"

    assert bootstrap.run_in_worker(work) == "ok"
    assert seen[0] != caller


def test_run_in_worker_propagates_error():
    error = LimitReachedError("max_jobs_opened", 1)

    def work():
        raise error

    with pytest.raises(LimitReachedError) as info:
        bootstrap.run_in_worker(work)
    assert info.value is error


# --- run_daily ---


class FakePage:
    def __init__(self):
        self.closed = False
        self.events: list[str] = []

    def close(self):
        self.closed = True


class FakePlaywright:
    """Falla si alguien intenta lanzar un navegador."""

    def __getattr__(self, name):
        raise AssertionError(f"acceso inesperado a playwright.{name}")


class FakeSyncPlaywright:
    def __init__(self, log):
        self.log = log

    def __call__(self):
        return self

    def __enter__(self):
        self.log.append("enter")
        return FakePlaywright()

    def __exit__(self, *exc):
        self.log.append("exit")
        return False


class EmptySource:
    def __init__(self, page, pacer, limits):
        self.page = page
        self.visited_pages = ()

    def search(self, search):
        card = JobPosting(
            job_id="1",
            title="Desarrollador PHP",
            company="Nubes Ficticias de Valencia S.L.",
            location="Valencia, España",
            workplace="remote",
            is_repost=False,
            url="https://example.com/jobs/1",
        )
        return SearchResult(cards=(card,), positions=(1,), skipped=())

    def open_job(self, posting):
        raise AssertionError("no debería abrir ofertas")


@pytest.fixture
def fakes(monkeypatch):
    state = {
        "page": FakePage(),
        "log": [],
        "connect_args": None,
        "chat_args": None,
        "released": [],
    }

    def fake_connect(playwright, cdp_url):
        state["connect_args"] = (playwright, cdp_url)
        return state["page"]

    def fake_chat(provider, schema, **kwargs):
        state["chat_args"] = (provider.model, provider.base_url)
        return object()

    monkeypatch.setattr(bootstrap, "sync_playwright", FakeSyncPlaywright(state["log"]))
    monkeypatch.setattr(bootstrap, "connect", fake_connect)
    monkeypatch.setattr(bootstrap.OllamaProvider, "build_structured_chat", fake_chat)
    monkeypatch.setattr(bootstrap, "LinkedInJobSource", EmptySource)
    monkeypatch.setattr(
        bootstrap.ollama_provider,
        "release_ollama",
        lambda url, model: state["released"].append((url, model)),
    )
    return state


def test_run_daily_assembles(tmp_path, fakes, monkeypatch):
    root = make_project(tmp_path)
    caller = threading.get_ident()
    original = bootstrap.run_daily_graph
    threads = []

    def spy(**kwargs):
        threads.append(threading.get_ident())
        return original(**kwargs)

    monkeypatch.setattr(bootstrap, "run_daily_graph", spy)
    result = bootstrap.run_daily(root)

    assert isinstance(result, DailyResult)
    assert (root / "data" / "offer-state.sqlite").is_file()
    assert len(list((root / "data" / "shortlists").glob("*.md"))) == 1
    assert fakes["page"].closed
    assert fakes["log"] == ["enter", "exit"]
    assert fakes["connect_args"][1] == "http://127.0.0.1:9222"
    assert fakes["chat_args"] == ("qwen3.5:9b", "http://127.0.0.1:11434")
    assert threads and threads[0] != caller


def test_run_daily_passes_memory_to_graph(tmp_path, fakes, monkeypatch):
    created = []

    class SpyMemory:
        def __init__(self, data_dir, ollama_base_url, llm_model):
            created.append((Path(data_dir), ollama_base_url, llm_model))
            self.closed = 0

        def close(self):
            self.closed += 1

    captured = {}

    original = bootstrap.run_daily_graph

    def fake_graph(**kwargs):
        captured.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(bootstrap, "Mem0SemanticMemory", SpyMemory)
    monkeypatch.setattr(bootstrap, "run_daily_graph", fake_graph)
    root = make_project(tmp_path)
    bootstrap.run_daily(root)

    assert created == [(root.resolve() / "data" / "mem0", "http://127.0.0.1:11434", "qwen3.5:9b")]
    assert isinstance(captured["memory"], SpyMemory)
    assert not (root / "data" / "mem0").exists()


def _closing_memory(monkeypatch):
    closed = []

    class ClosingMemory:
        def __init__(self, *args, **kwargs):
            pass

        def set_state(self, job_id, state):
            return True

        def remove(self, job_id):
            return True

        def similar(self, *args, **kwargs):
            return []

        def add(self, *args, **kwargs):
            return None

        def close(self):
            closed.append(1)

    monkeypatch.setattr(bootstrap, "Mem0SemanticMemory", ClosingMemory)
    return closed


def test_run_daily_closes_memory(tmp_path, fakes, monkeypatch):
    closed = _closing_memory(monkeypatch)
    bootstrap.run_daily(make_project(tmp_path))
    assert closed == [1]


def test_run_daily_closes_memory_on_error(tmp_path, fakes, monkeypatch):
    closed = _closing_memory(monkeypatch)

    def boom(**kwargs):
        raise LimitReachedError("max_jobs_opened", 1)

    monkeypatch.setattr(bootstrap, "run_daily_graph", boom)
    with pytest.raises(LimitReachedError):
        bootstrap.run_daily(make_project(tmp_path))
    assert closed == [1]


def test_mark_offer_closes_memory(tmp_path, monkeypatch):
    closed = _closing_memory(monkeypatch)
    bootstrap.mark_offer(tmp_path, "applied", "123")
    bootstrap.reopen_offer(tmp_path, "123")
    assert closed == [1, 1]


def test_mark_and_list_offers(tmp_path, monkeypatch):
    from datetime import UTC, datetime

    class NullMemory:
        def __init__(self, *args, **kwargs):
            pass

        def set_state(self, job_id, state):
            return True

        def remove(self, job_id):
            return True

        def close(self):
            pass

    monkeypatch.setattr(bootstrap, "Mem0SemanticMemory", NullMemory)

    at = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    record = bootstrap.mark_offer(tmp_path, "applied", "123", at)
    assert record.memory == "updated"
    assert record.record.job_id == "123"
    assert record.record.state == "applied"
    assert [r.job_id for r in bootstrap.list_offers(tmp_path)] == ["123"]
    assert bootstrap.list_offers(tmp_path, "rejected") == []
    assert bootstrap.reopen_offer(tmp_path, "123").removed is True
    assert bootstrap.reopen_offer(tmp_path, "123").removed is False
    assert bootstrap.list_offers(tmp_path) == []


class RaisingSource(EmptySource):
    error: Exception

    def search(self, search):
        raise self.error


def _raising_source(error):
    return type("RaisingSourceWith", (RaisingSource,), {"error": error})


def test_next_run_fails_environment_check_after_block(tmp_path, fakes, monkeypatch):
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)
    monkeypatch.setattr(bootstrap, "LinkedInJobSource", _raising_source(RunBlockedError("captcha")))
    root = make_project(tmp_path)
    assert bootstrap.check_environment(root) == []

    with pytest.raises(RunBlockedError):
        bootstrap.run_daily(root)

    assert (root / "data" / "run-block").is_file()
    problems = bootstrap.check_environment(root)
    assert len(problems) == 1
    assert "captcha" in problems[0]
    lines = (root / "data" / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert '"outcome": "blocked"' in lines[0]

    (root / "data" / "run-block").unlink()
    assert bootstrap.check_environment(root) == []


def test_check_environment_passes_after_login_required(tmp_path, fakes, monkeypatch):
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", lambda url, model: None)
    monkeypatch.setattr(bootstrap, "LinkedInJobSource", _raising_source(LoginRequiredError()))
    root = make_project(tmp_path)

    with pytest.raises(LoginRequiredError):
        bootstrap.run_daily(root)

    assert not (root / "data" / "run-block").exists()
    assert bootstrap.check_environment(root) == []
    lines = (root / "data" / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert '"error_code": "LOGIN_REQUIRED"' in lines[0]
    assert '"outcome": "error"' in lines[0]


def test_run_daily_never_launches_browser(tmp_path, fakes):
    # FakePlaywright falla con cualquier acceso, `chromium.launch` incluido.
    bootstrap.run_daily(make_project(tmp_path))
    assert fakes["connect_args"] is not None


def test_run_daily_closes_tab_on_error(tmp_path, fakes, monkeypatch):
    def boom(**kwargs):
        raise LimitReachedError("max_jobs_opened", 1)

    monkeypatch.setattr(bootstrap, "run_daily_graph", boom)
    with pytest.raises(LimitReachedError):
        bootstrap.run_daily(make_project(tmp_path))
    assert fakes["page"].closed
    assert fakes["log"] == ["enter", "exit"]


def test_run_daily_warns_once(tmp_path, fakes, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", bootstrap.TRACING_PLACEHOLDER)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bootstrap.run_daily(make_project(tmp_path))
    mine = [w for w in caught if "LANGSMITH" in str(w.message)]
    assert len(mine) == 1
    assert issubclass(mine[0].category, UserWarning)
    assert os.environ["LANGSMITH_TRACING"] == "false"


def test_run_daily_no_warning_with_real_key(tmp_path, fakes, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", FAKE_KEY)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bootstrap.run_daily(make_project(tmp_path))
    assert not [w for w in caught if "LANGSMITH" in str(w.message)]


def _assert_run_daily_refused(root, fakes, monkeypatch, signal, original):
    def no_source(*args, **kwargs):
        raise AssertionError("no debería crearse la fuente")

    monkeypatch.setattr(bootstrap, "LinkedInJobSource", no_source)
    runs = root / "data" / "runs.jsonl"
    with pytest.raises(RunBlockedError) as info:
        bootstrap.run_daily(root)
    assert info.value.signal == signal
    message = str(info.value)
    assert signal in message
    assert "data/run-block" in message
    assert "ya existía" in message
    assert "se escribe" not in message.lower()
    assert fakes["connect_args"] is None
    assert fakes["log"] == []
    assert fakes["chat_args"] is None
    assert not runs.exists()
    assert (root / "data" / "run-block").read_text(encoding="utf-8") == original


def test_run_daily_refusal_message_says_block_already_exists(tmp_path, fakes, monkeypatch):
    root = make_project(tmp_path)
    content = '{"signal": "captcha", "date": "2026-12-03T09:30:00+00:00"}'
    _write_run_block(root, content)
    _assert_run_daily_refused(root, fakes, monkeypatch, "captcha", content)


def test_run_daily_refuses_with_run_block(tmp_path, fakes, monkeypatch):
    root = make_project(tmp_path)
    content = '{"signal": "captcha", "date": "2026-12-03T09:30:00+00:00"}'
    _write_run_block(root, content)
    _assert_run_daily_refused(root, fakes, monkeypatch, "captcha", content)


def test_run_daily_refuses_with_unreadable_run_block(tmp_path, fakes, monkeypatch):
    root = make_project(tmp_path)
    _write_run_block(root, "{no es json")
    _assert_run_daily_refused(root, fakes, monkeypatch, "unknown", "{no es json")


def test_run_daily_fails_before_browser(tmp_path, fakes):
    first = tmp_path / "a"
    first.mkdir()
    bad = make_project(first)
    (bad / "config" / "criteria.yaml").write_text("no: valido\n", encoding="utf-8")
    with pytest.raises(InvalidCriteriaError):
        bootstrap.run_daily(bad)

    other = tmp_path / "b"
    other.mkdir()
    no_profile = make_project(other, profile=False)
    with pytest.raises(ConfigNotFoundError):
        bootstrap.run_daily(no_profile)

    assert fakes["connect_args"] is None
    assert fakes["log"] == []


@pytest.mark.parametrize(
    ("missing", "filename"),
    [("profile", "profile.md"), ("criteria", "criteria.yaml")],
)
def test_run_daily_config_not_found(tmp_path, fakes, missing, filename):
    root = make_project(tmp_path, **{missing: False})

    with pytest.raises(ConfigNotFoundError) as info:
        bootstrap.run_daily(root)

    error = info.value
    assert error.code == "CONFIG_NOT_FOUND"
    assert error.path == str(root / "config" / filename)
    assert isinstance(error.__cause__, FileNotFoundError)
    assert fakes["connect_args"] is None
    assert fakes["log"] == []
    assert not fakes["page"].closed
    assert not (root / "data").exists()


def test_run_daily_browser_unavailable_writes_nothing(tmp_path, fakes, monkeypatch):
    def refuse(playwright, cdp_url):
        raise BrowserUnavailableError(cdp_url, "sin Chrome")

    monkeypatch.setattr(bootstrap, "connect", refuse)
    root = make_project(tmp_path)
    with pytest.raises(BrowserUnavailableError):
        bootstrap.run_daily(root)
    shortlists = root / "data" / "shortlists"
    assert not shortlists.exists() or not list(shortlists.glob("*.md"))
    assert not fakes["page"].closed


# --- .env.example ---


def test_env_example_variables():
    names = {
        line.split("=", 1)[0].strip()
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    }
    assert "OPENAI_API_KEY" not in names
    assert {"OLLAMA_BASE_URL", "OLLAMA_MODEL", "CHROME_CDP_URL"} <= names
    assert {
        "LANGSMITH_TRACING",
        "LANGSMITH_ENDPOINT",
        "LANGSMITH_API_KEY",
        "LANGSMITH_AGENT_ID",
        "LANGSMITH_AGENT_ENVIRONMENT",
    } <= names
    assert "OPENAI_API_KEY" not in (ROOT / ".env.example").read_text(encoding="utf-8")


def _similar_memory(monkeypatch, *, result=None, fail=None):
    events = []

    class SimilarMemory:
        def __init__(self, *args, **kwargs):
            events.append(("init", args))

        def similar_to(self, job_id, *, limit):
            events.append(("similar_to", job_id, limit))
            if fail is not None:
                raise fail
            return result

        def close(self):
            events.append(("close",))

    monkeypatch.setattr(bootstrap, "Mem0SemanticMemory", SimilarMemory)
    return events


def test_similar_offers_closes_memory(tmp_path, monkeypatch):
    from job_helper.application.offer_results import RelatedOffer

    related = [RelatedOffer("2", "Dos", "Beta", "applied", 0.5)]
    events = _similar_memory(monkeypatch, result=related)

    result = bootstrap.similar_offers(tmp_path, "1", limit=5)

    assert result.job_id == "1"
    assert result.offers == tuple(related)
    assert ("similar_to", "1", 5) in events
    assert events[-1] == ("close",)
    assert events[0][1][0] == tmp_path / "data" / "mem0"
    assert not (tmp_path / "data" / "offers.db").exists()


def test_similar_offers_default_limit_is_10(tmp_path, monkeypatch):
    events = _similar_memory(monkeypatch, result=[])

    bootstrap.similar_offers(tmp_path, "1")

    assert ("similar_to", "1", 10) in events


def test_similar_offers_closes_memory_on_error(tmp_path, monkeypatch):
    from job_helper.shared.errors import SemanticMemoryError

    events = _similar_memory(monkeypatch, fail=SemanticMemoryError("caída"))

    with pytest.raises(SemanticMemoryError):
        bootstrap.similar_offers(tmp_path, "1")
    assert events[-1] == ("close",)


def test_run_daily_releases_ollama_model(tmp_path, fakes):
    bootstrap.run_daily(make_project(tmp_path))
    assert [model for _, model in fakes["released"]] == ["qwen3.5:9b"]


def test_run_daily_releases_ollama_model_on_error(tmp_path, fakes, monkeypatch):
    def boom(**kwargs):
        raise LimitReachedError("max_jobs_opened", 1)

    monkeypatch.setattr(bootstrap, "run_daily_graph", boom)
    with pytest.raises(LimitReachedError):
        bootstrap.run_daily(make_project(tmp_path))
    assert len(fakes["released"]) == 1


def _spy_store(monkeypatch):
    """Cuenta los cierres del almacén que abre `bootstrap`."""
    closed = []
    real_open = bootstrap.open_offer_store

    def spying_open(root):
        store = real_open(root)
        real_close = store.close

        def close():
            closed.append("store")
            real_close()

        store.close = close
        return store

    monkeypatch.setattr(bootstrap, "open_offer_store", spying_open)
    return closed


def test_reopen_offer_returns_result_with_job_id(tmp_path, monkeypatch):
    _closing_memory(monkeypatch)
    bootstrap.mark_offer(tmp_path, "applied", "123")

    result = bootstrap.reopen_offer(tmp_path, "123")

    assert result == ReopenResult("123", True, True)
    again = bootstrap.reopen_offer(tmp_path, "123")
    assert again.job_id == "123"
    assert again.removed is False
    assert bootstrap.list_offers(tmp_path) == []


def test_reopen_offer_closes_memory_and_store_on_error(tmp_path, monkeypatch):
    closed = _closing_memory(monkeypatch)
    stores = _spy_store(monkeypatch)

    def boom(*args, **kwargs):
        raise RuntimeError("fallo del caso de uso")

    monkeypatch.setattr(bootstrap.reopen_offer_use_case, "reopen_offer", boom)
    with pytest.raises(RuntimeError):
        bootstrap.reopen_offer(tmp_path, "123")
    assert closed == [1]
    assert stores == ["store"]


def test_mark_offer_closes_memory_and_store_on_error(tmp_path, monkeypatch):
    closed = _closing_memory(monkeypatch)
    stores = _spy_store(monkeypatch)

    def boom(*args, **kwargs):
        raise RuntimeError("fallo del caso de uso")

    monkeypatch.setattr(bootstrap.mark_offer_use_case, "mark_offer", boom)
    with pytest.raises(RuntimeError):
        bootstrap.mark_offer(tmp_path, "applied", "123")
    assert closed == [1]
    assert stores == ["store"]


def test_mark_and_reopen_store_closed_on_success(tmp_path, monkeypatch):
    _closing_memory(monkeypatch)
    stores = _spy_store(monkeypatch)

    bootstrap.mark_offer(tmp_path, "applied", "123")
    bootstrap.reopen_offer(tmp_path, "123")

    assert stores == ["store", "store"]


def test_bootstrap_has_no_parse_job_ref_and_reexports_types():
    assert not hasattr(bootstrap, "parse_job_ref")
    assert get_args(bootstrap.MarkAction) == ("applied", "rejected")
    assert bootstrap.OfferState is OfferState
    assert bootstrap.MarkResult is MarkResult
    assert bootstrap.ReopenResult is ReopenResult
    assert bootstrap.TailorResult is TailorResult


# --- forget_old_data: raíz temporal y memoria falsa, sin Mem0 ni Ollama ---

FORGET_NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
FORGET_OLD = FORGET_NOW - timedelta(days=400)
FORGET_RECENT = FORGET_NOW - timedelta(days=30)


def _seed_forget_data(root: Path) -> None:
    """Datos viejos y recientes en los cinco almacenes de una raíz temporal."""
    store = bootstrap.open_offer_store(root)
    try:
        store.record("old", score=None, excluded_rule=None, seen_at=FORGET_OLD)
        store.record("recent", score=None, excluded_rule=None, seen_at=FORGET_RECENT)
    finally:
        store.close()
    shortlists = root / "data" / "shortlists"
    shortlists.mkdir(parents=True)
    (shortlists / "2024-06-01.md").write_text("# viejo\n", encoding="utf-8")
    (shortlists / "2026-11-01.md").write_text("# reciente\n", encoding="utf-8")
    runs = root / "data" / "runs.jsonl"
    old_run = json.dumps({"started_at": FORGET_OLD.isoformat()})
    new_run = json.dumps({"started_at": FORGET_RECENT.isoformat()})
    runs.write_text(f"{old_run}\n{{no es json\n{new_run}\n", encoding="utf-8")
    tailored = root / "data" / "tailored"
    tailored.mkdir(parents=True)
    (tailored / f"{FORGET_OLD.date().isoformat()}-old.tex").write_text(
        "cv viejo\n", encoding="utf-8"
    )
    (tailored / f"{FORGET_RECENT.date().isoformat()}-recent.tex").write_text(
        "cv reciente\n", encoding="utf-8"
    )


def _snapshot(root: Path) -> dict[str, bytes]:
    data = root / "data"
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(data.rglob("*"))
        if path.is_file()
    }


def _forget_memory(monkeypatch, saved: dict[str, datetime | None]) -> list[int]:
    """Sustituye la memoria de `bootstrap` por una falsa con el contrato de `forget_before`.

    `saved` guarda `saved_at` por id y es compartido entre aperturas, como los datos de Mem0.
    """
    closed: list[int] = []

    class FakeMemory:
        def __init__(self, *args, **kwargs):
            self.saved = saved

        def forget_before(self, cutoff, *, dry_run):
            old = [key for key, value in self.saved.items() if value and value < cutoff]
            unreadable = [key for key, value in self.saved.items() if value is None]
            if not dry_run:
                for key in old:
                    del self.saved[key]
            return ForgetCount(affected=len(old), unreadable=len(unreadable))

        def close(self):
            closed.append(1)

    monkeypatch.setattr(bootstrap, "Mem0SemanticMemory", FakeMemory)
    return closed


def test_forget_old_data_dry_run_counts_what_the_real_run_deletes(tmp_path, monkeypatch):
    root = tmp_path
    _seed_forget_data(root)
    saved: dict[str, datetime | None] = {
        "m-old": FORGET_OLD,
        "m-recent": FORGET_RECENT,
        "m-nodate": None,
    }
    _forget_memory(monkeypatch, saved)
    before = _snapshot(root)

    dry = bootstrap.forget_old_data(root, dry_run=True, now=FORGET_NOW)

    assert dry.dry_run is True
    assert _snapshot(root) == before
    assert saved == {"m-old": FORGET_OLD, "m-recent": FORGET_RECENT, "m-nodate": None}

    real = bootstrap.forget_old_data(root, now=FORGET_NOW)

    assert real.dry_run is False
    assert [item.count for item in dry.stores] == [item.count for item in real.stores]
    assert [item.count for item in real.stores] == [
        ForgetCount(affected=1),
        ForgetCount(affected=1, unreadable=1),
        ForgetCount(affected=1),
        ForgetCount(affected=1, unreadable=1),
        ForgetCount(affected=1),
    ]
    assert _snapshot(root) != before
    assert not (root / "data" / "tailored" / f"{FORGET_OLD.date().isoformat()}-old.tex").exists()
    assert (root / "data" / "tailored" / f"{FORGET_RECENT.date().isoformat()}-recent.tex").exists()


def test_forget_old_data_second_run_finds_nothing(tmp_path, monkeypatch):
    _seed_forget_data(tmp_path)
    _forget_memory(monkeypatch, {"m-old": FORGET_OLD})
    bootstrap.forget_old_data(tmp_path, now=FORGET_NOW)

    again = bootstrap.forget_old_data(tmp_path, now=FORGET_NOW)

    assert [item.count.affected for item in again.stores] == [0, 0, 0, 0, 0]
    assert again.failed == ()


def test_forget_old_data_does_not_touch_the_run_block(tmp_path, monkeypatch):
    _seed_forget_data(tmp_path)
    _forget_memory(monkeypatch, {})
    block = _write_run_block(tmp_path, '{"signal": "captcha", "date": "2024-01-01T00:00:00+00:00"}')
    before = block.read_bytes()

    bootstrap.forget_old_data(tmp_path, now=FORGET_NOW)

    assert block.read_bytes() == before


def test_forget_old_data_injects_tailored_store(tmp_path, monkeypatch):
    captured = {}
    sentinel = object()

    def spy(now, **kwargs):
        captured["now"] = now
        captured.update(kwargs)
        return sentinel

    monkeypatch.setattr(forget_use_case, "forget_old_data", spy)
    tailored = tmp_path / "data" / "tailored"
    tailored.mkdir(parents=True)
    (tailored / "2024-01-01-1.tex").write_text("cv viejo\n", encoding="utf-8")

    assert bootstrap.forget_old_data(tmp_path, dry_run=True, now=FORGET_NOW) is sentinel

    assert captured["now"] == FORGET_NOW
    assert captured["dry_run"] is True
    assert isinstance(captured["tailored"], FileTailoredDocuments)
    assert captured["tailored"].forget_before(
        FORGET_NOW - timedelta(days=365), dry_run=True
    ) == ForgetCount(affected=1)


def test_forget_old_data_closes_memory_and_store(tmp_path, monkeypatch):
    closed = _forget_memory(monkeypatch, {})
    stores = _spy_store(monkeypatch)

    bootstrap.forget_old_data(tmp_path, now=FORGET_NOW)

    assert closed == [1]
    assert stores == ["store"]


def test_forget_old_data_closes_memory_and_store_on_error(tmp_path, monkeypatch):
    closed = _forget_memory(monkeypatch, {})
    stores = _spy_store(monkeypatch)

    def boom(*args, **kwargs):
        raise RuntimeError("fallo no previsto")

    monkeypatch.setattr(forget_use_case, "forget_old_data", boom)
    with pytest.raises(RuntimeError):
        bootstrap.forget_old_data(tmp_path, now=FORGET_NOW)

    assert closed == [1]
    assert stores == ["store"]


def test_run_daily_does_not_forget_old_data(tmp_path, fakes, monkeypatch):
    root = make_project(tmp_path)
    _seed_forget_data(root)
    _closing_memory(monkeypatch)

    def must_not_forget(*args, **kwargs):
        pytest.fail("run_daily no debe olvidar datos")

    monkeypatch.setattr(forget_use_case, "forget_old_data", must_not_forget)
    before_runs = (root / "data" / "runs.jsonl").read_bytes()

    bootstrap.run_daily(root)

    assert (root / "data" / "runs.jsonl").read_bytes().startswith(before_runs)
    store = bootstrap.open_offer_store(root)
    try:
        assert store.get("old") is not None
    finally:
        store.close()
    assert len(list((root / "data" / "shortlists").glob("*.md"))) == 3


# --- run_tailor: raíz temporal, plantilla falsa y dobles, sin Ollama ni red ---

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TAILOR_NOW = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
TAILOR_MASTER = (FIXTURES / "master_cv.md").read_text(encoding="utf-8")
TAILOR_CV_TEMPLATE = (FIXTURES / "cv_template.tex").read_text(encoding="utf-8")
TAILOR_LETTER_TEMPLATE = (FIXTURES / "cover_letter_template.md").read_text(encoding="utf-8")
TAILOR_OFFER_TEXT = "Puesto Beta en Empresa Falsa. Descripción de la oferta."
TAILOR_URL = "http://127.0.0.1:11434"
TAILOR_MODEL = "qwen3.5:9b"


def _fake_config(root: Path) -> None:
    config = root / "config"
    config.mkdir(parents=True, exist_ok=True)
    for name in ("master_cv.md", "cv_template.tex", "cover_letter_template.md"):
        (config / name).write_text((FIXTURES / name).read_text(encoding="utf-8"), encoding="utf-8")


def _install_tailor_doubles(
    monkeypatch,
    root,
    *,
    offer_text: str | None = TAILOR_OFFER_TEXT,
    release_error=None,
    real_model: bool = False,
):
    """Sustituye la memoria, el modelo y la liberación de Ollama por dobles en memoria.

    Con `real_model`, deja `ModelTailor` real para que llame al chat del proveedor.
    """
    _fake_config(root)
    state = {
        "chats": [],
        "models": [],
        "released": [],
        "memory": None,
        "tracing_in_use_case": [],
    }

    class FakeMemory:
        def __init__(self, *args, **kwargs):
            self.args = args
            self.calls = []
            self.closed = 0
            state["memory"] = self

        def load_text(self, job_id):
            self.calls.append(job_id)
            return offer_text

        def close(self):
            self.closed += 1

    class FakeModel:
        def __init__(self, provider):
            self.base_url = provider.base_url
            self.model = provider.model
            state["models"].append(self)
            state["chats"].append(
                (provider.model, provider.base_url, os.environ.get("LANGSMITH_TRACING"))
            )

        def tailor_cv(self, offer_text_arg, master):
            state["tracing_in_use_case"].append(os.environ.get("LANGSMITH_TRACING"))
            return CvDraft(
                "Resumen adaptado", ("skill-backend",), ("proj-alpha", "role-beta"), "análisis"
            )

        def tailor_letter(self, offer_text_arg, master, draft):
            return LetterDraft(("Apertura", "Relevancia", "Motivación"), draft.ids)

    def fake_release(url, model):
        state["released"].append((url, model))
        if release_error is not None:
            raise release_error

    def must_not_call(*args, **kwargs):
        raise AssertionError("run_tailor no debe comprobar el entorno ni abrir el navegador")

    real_create_provider = bootstrap.create_provider

    def sin_comprobacion_de_red(environ):
        """Crea el proveedor real del entorno y sustituye su comprobación por una sin red."""
        provider = real_create_provider(environ)
        provider.check = lambda: None
        return provider

    monkeypatch.setattr(bootstrap, "create_provider", sin_comprobacion_de_red)
    monkeypatch.setattr(bootstrap, "Mem0SemanticMemory", FakeMemory)
    if not real_model:
        monkeypatch.setattr(bootstrap, "ModelTailor", FakeModel)
    monkeypatch.setattr(bootstrap.ollama_provider, "release_ollama", fake_release)
    monkeypatch.setattr(bootstrap, "check_environment", must_not_call)
    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", must_not_call)
    monkeypatch.setattr(bootstrap, "sync_playwright", must_not_call)
    return state


def test_run_tailor_writes_cv_and_letter_with_doubles(tmp_path, monkeypatch):
    state = _install_tailor_doubles(monkeypatch, tmp_path)

    result = bootstrap.run_tailor(tmp_path, "42", letter=True, now=TAILOR_NOW)

    assert isinstance(result, TailorResult)
    assert result.files == (
        "data/tailored/2026-12-09-42-CV-nombre-falso-sin-empresa.tex",
        "data/tailored/2026-12-09-42-cover-letter-nombre-falso-sin-empresa.md",
    )
    assert result.generated_on == TAILOR_NOW.date()
    assert result.tracing_disabled is True
    assert state["memory"].calls == ["42"]
    assert state["tracing_in_use_case"] == ["false"]
    tailored = tmp_path / "data" / "tailored"
    cv = (tailored / "2026-12-09-42-CV-nombre-falso-sin-empresa.tex").read_text(encoding="utf-8")
    letter = (tailored / "2026-12-09-42-cover-letter-nombre-falso-sin-empresa.md").read_text(
        encoding="utf-8"
    )
    assert "%%" not in cv
    assert "%%" not in letter
    assert "Resumen adaptado" in cv
    assert r"\documentclass{article}" in cv
    assert "Nombre Falso" in letter
    assert "Apertura" in letter
    assert "Atentamente," in letter


def test_run_tailor_without_letter_writes_only_the_cv(tmp_path, monkeypatch):
    _install_tailor_doubles(monkeypatch, tmp_path)

    result = bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert result.files == ("data/tailored/2026-12-09-42-CV-nombre-falso-sin-empresa.tex",)
    assert not (
        tmp_path / "data" / "tailored" / "2026-12-09-42-cover-letter-nombre-falso-sin-empresa.md"
    ).exists()


def test_run_tailor_reads_letter_template_only_with_letter(tmp_path, monkeypatch):
    _install_tailor_doubles(monkeypatch, tmp_path)
    calls = []
    original = bootstrap.load_cover_letter_template

    def spy(path):
        calls.append(Path(path))
        return original(path)

    monkeypatch.setattr(bootstrap, "load_cover_letter_template", spy)

    bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)
    assert calls == []

    bootstrap.run_tailor(tmp_path, "42", letter=True, force=True, now=TAILOR_NOW)
    assert calls == [tmp_path / "config" / "cover_letter_template.md"]


def test_run_tailor_reads_letter_template_with_letter_only(tmp_path, monkeypatch):
    _install_tailor_doubles(monkeypatch, tmp_path)
    calls = []
    original = bootstrap.load_cover_letter_template

    def spy(path):
        calls.append(Path(path))
        return original(path)

    monkeypatch.setattr(bootstrap, "load_cover_letter_template", spy)

    result = bootstrap.run_tailor(tmp_path, "42", letter_only=True, now=TAILOR_NOW)

    assert calls == [tmp_path / "config" / "cover_letter_template.md"]
    assert result.files == ("data/tailored/2026-12-09-42-cover-letter-nombre-falso-sin-empresa.md",)
    tailored = tmp_path / "data" / "tailored"
    assert [path.name for path in tailored.iterdir()] == [
        "2026-12-09-42-cover-letter-nombre-falso-sin-empresa.md"
    ]


def test_run_tailor_letter_only_without_letter_template_raises_config_not_found(
    tmp_path, monkeypatch
):
    _install_tailor_doubles(monkeypatch, tmp_path)
    (tmp_path / "config" / "cover_letter_template.md").unlink()

    with pytest.raises(ConfigNotFoundError) as info:
        bootstrap.run_tailor(tmp_path, "42", letter_only=True, now=TAILOR_NOW)

    assert (info.value.kind, info.value.code) == ("NOT_FOUND", "CONFIG_NOT_FOUND")
    assert info.value.path == str(tmp_path / "config" / "cover_letter_template.md")
    assert not (tmp_path / "data" / "tailored").exists()


def test_run_tailor_letter_only_passes_the_flag_to_the_use_case(tmp_path, monkeypatch):
    _install_tailor_doubles(monkeypatch, tmp_path)
    captured = {}
    original = TailorResult(("data/tailored/2026-12-09-42.md",), TAILOR_NOW.date())

    def spy(*ports, **kwargs):
        captured["ports"] = ports
        captured["kwargs"] = kwargs
        return original

    monkeypatch.setattr(bootstrap.tailor_use_case, "tailor_documents", spy)

    result = bootstrap.run_tailor(tmp_path, "42", letter_only=True, now=TAILOR_NOW)

    assert captured["kwargs"]["letter"] is False
    assert captured["kwargs"]["letter_only"] is True
    assert captured["kwargs"]["letter_template"] == TAILOR_LETTER_TEMPLATE
    assert captured["kwargs"]["cv_template"] == TAILOR_CV_TEMPLATE
    assert len(captured["ports"]) == 4
    assert result.tracing_disabled is True
    assert result.files == original.files


def test_run_tailor_passes_templates_and_flags_to_use_case(tmp_path, monkeypatch):
    _install_tailor_doubles(monkeypatch, tmp_path)
    captured = {}
    original = TailorResult(("data/tailored/2026-12-09-42.tex (conservado)",), TAILOR_NOW.date())

    def spy(*ports, **kwargs):
        captured["ports"] = ports
        captured["kwargs"] = kwargs
        return original

    monkeypatch.setattr(bootstrap.tailor_use_case, "tailor_documents", spy)

    result = bootstrap.run_tailor(tmp_path, "42", letter=True, force=True, now=TAILOR_NOW)

    assert result is not original
    assert result.tracing_disabled is True
    assert result.files == original.files
    assert result.generated_on == original.generated_on
    assert original.tracing_disabled is False
    assert captured["kwargs"]["job_id"] == "42"
    assert captured["kwargs"]["generated_on"] == TAILOR_NOW.date()
    assert captured["kwargs"]["letter"] is True
    assert captured["kwargs"]["force"] is True
    assert captured["kwargs"]["master_text"] == TAILOR_MASTER
    assert captured["kwargs"]["cv_template"] == TAILOR_CV_TEMPLATE
    assert captured["kwargs"]["letter_template"] == TAILOR_LETTER_TEMPLATE
    assert len(captured["ports"]) == 4


def test_run_tailor_disables_tracing_and_restores_it(tmp_path, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", FAKE_KEY)
    state = _install_tailor_doubles(monkeypatch, tmp_path)
    monkeypatch.setattr(
        bootstrap, "configure_tracing", lambda environ: pytest.fail("configure_tracing")
    )

    result = bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert state["chats"] == [(TAILOR_MODEL, TAILOR_URL, "false")]
    assert state["tracing_in_use_case"] == ["false"]
    assert os.environ["LANGSMITH_TRACING"] == "true"
    assert os.environ["LANGSMITH_API_KEY"] == FAKE_KEY
    assert result.tracing_disabled is True


def test_run_tailor_restores_tracing_on_error(tmp_path, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "TRUE")
    state = _install_tailor_doubles(monkeypatch, tmp_path, offer_text=None)

    with pytest.raises(OfferTextNotFoundError) as info:
        bootstrap.run_tailor(tmp_path, "42", letter=True, now=TAILOR_NOW)

    assert (info.value.kind, info.value.code) == ("NOT_FOUND", "OFFER_TEXT_NOT_FOUND")
    assert state["chats"][0][2] == "false"
    assert state["tracing_in_use_case"] == []
    assert os.environ["LANGSMITH_TRACING"] == "TRUE"
    assert state["memory"].closed == 1
    assert state["released"] == [(TAILOR_URL, TAILOR_MODEL)]
    assert not (tmp_path / "data" / "tailored").exists()


def test_run_tailor_removes_tracing_variable_when_it_was_absent(tmp_path, monkeypatch):
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    _install_tailor_doubles(monkeypatch, tmp_path)

    bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert "LANGSMITH_TRACING" not in os.environ


def test_run_tailor_restores_tracing_when_releasing_ollama_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    _install_tailor_doubles(monkeypatch, tmp_path, release_error=OSError("sin conexión"))

    with pytest.raises(OSError, match="sin conexión"):
        bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert os.environ["LANGSMITH_TRACING"] == "true"


def test_run_tailor_closes_memory_store_and_releases_ollama(tmp_path, monkeypatch):
    state = _install_tailor_doubles(monkeypatch, tmp_path)
    stores = _spy_store(monkeypatch)

    bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert state["memory"].closed == 1
    assert stores == ["store"]
    assert state["released"] == [(TAILOR_URL, TAILOR_MODEL)]


def test_run_tailor_skips_environment_and_browser(tmp_path, monkeypatch):
    state = _install_tailor_doubles(monkeypatch, tmp_path)

    assert bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW).files != ()

    assert state["chats"] == [(TAILOR_MODEL, TAILOR_URL, "false")]
    assert state["models"][0].base_url == TAILOR_URL
    assert state["models"][0].model == TAILOR_MODEL
    assert (tmp_path / "config" / "master_cv.md").read_text(encoding="utf-8") == TAILOR_MASTER


def test_run_daily_tracing_configuration_unchanged(tmp_path, fakes, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", FAKE_KEY)
    calls = []
    original = bootstrap.configure_tracing

    def spy(environ):
        calls.append(dict(environ))
        return original(environ)

    monkeypatch.setattr(bootstrap, "configure_tracing", spy)

    bootstrap.run_daily(make_project(tmp_path))

    assert len(calls) == 1
    assert os.environ["LANGSMITH_TRACING"] == "true"


# --- proveedor de modelos (MODEL_PROVIDER) ---


_FALSE_ANSWERS = {
    ScoreResponse: lambda: {
        "stack": {"score": 7, "reason": "Pila coincidente", "evidence": "Python"},
        "seniority": {"score": 6, "reason": "Nivel medio", "evidence": ""},
        "workplace_location": {"score": 8, "reason": "Remoto", "evidence": "remote"},
        "salary": {"score": None, "reason": "Sin dato", "evidence": ""},
        "company_size": {"score": 5, "reason": "Tamaño medio", "evidence": ""},
    },
    CvResponse: lambda: {
        "analysis": "Análisis falso",
        "summary": "Resumen adaptado",
        "skills": ["skill-backend"],
        "ids": ["proj-alpha", "role-beta"],
    },
    LetterResponse: lambda: {
        "paragraphs": ["Apertura", "Relevancia", "Motivación"],
        "ids": ["proj-alpha", "role-beta"],
    },
}


class _FalseChat:
    """Chat de prueba: responde con un dato válido del esquema pedido y registra la llamada."""

    def __init__(self, provider, schema):
        self._provider = provider
        self._schema = schema

    def invoke(self, messages):
        self._provider.calls.append(self._schema)
        return _FALSE_ANSWERS[self._schema]()


class FalseProvider:
    """Proveedor de prueba registrado con un nombre propio; no toca la red."""

    model = "falso:1"
    base_url = "http://falso.invalid"
    data_recipient = None

    def __init__(self):
        self.chats: list[type] = []
        self.calls: list[type] = []
        self.checks = 0
        self.released = 0

    def build_structured_chat(self, schema, *, max_tokens, context_tokens=None):
        self.chats.append(schema)
        return _FalseChat(self, schema)

    def check(self):
        self.checks += 1
        return None

    def release(self):
        self.released += 1

    def classify_error(self, error):
        return None


@pytest.fixture
def false_provider(monkeypatch):
    provider = FalseProvider()
    monkeypatch.setitem(provider_registry.PROVIDERS, "falso", lambda environ: provider)
    monkeypatch.setenv("MODEL_PROVIDER", "falso")
    return provider


class ScorableSource(EmptySource):
    """Fuente con una oferta que pasa los filtros y se puede abrir."""

    def search(self, search):
        card = JobPosting(
            job_id="2",
            title="Backend Python",
            company="Nubes Ficticias de Valencia S.L.",
            location="Valencia, España",
            workplace="remote",
            is_repost=False,
            url="https://example.com/jobs/2",
        )
        return SearchResult(cards=(card,), positions=(1,), skipped=())

    def open_job(self, posting):
        return posting.model_copy(
            update={"description": "Descripción de la oferta", "salary_text": "50k"}
        )


def test_fake_provider_runs_daily(tmp_path, fakes, false_provider, monkeypatch):
    _closing_memory(monkeypatch)
    monkeypatch.setattr(bootstrap, "LinkedInJobSource", ScorableSource)
    root = make_project(tmp_path)

    result = bootstrap.run_daily(root)

    assert isinstance(result, DailyResult)
    assert ScoreResponse in false_provider.calls
    assert result.score_errors == ()
    assert [entry.job_id for entry in result.top] == ["2"]
    assert result.top[0].scores["stack"] == 7.0
    assert false_provider.released == 1
    assert fakes["released"] == []


def test_fake_provider_releases_after_daily_error(tmp_path, fakes, false_provider, monkeypatch):
    def boom(**kwargs):
        raise LimitReachedError("max_jobs_opened", 1)

    monkeypatch.setattr(bootstrap, "run_daily_graph", boom)
    with pytest.raises(LimitReachedError):
        bootstrap.run_daily(make_project(tmp_path))
    assert false_provider.released == 1


def test_fake_provider_runs_tailor(tmp_path, monkeypatch, false_provider):
    state = _install_tailor_doubles(monkeypatch, tmp_path, real_model=True)

    result = bootstrap.run_tailor(tmp_path, "42", letter=True, now=TAILOR_NOW)

    assert false_provider.calls == [CvResponse, LetterResponse]
    assert state["released"] == []
    assert false_provider.released == 1
    assert result.tracing_disabled is True
    cv = (tmp_path / result.files[0]).read_text(encoding="utf-8")
    letter = (tmp_path / result.files[1]).read_text(encoding="utf-8")
    assert "Resumen adaptado" in cv
    assert "Apertura" in letter


def test_embedding_preflight_does_not_depend_on_provider(tmp_path, false_provider, monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.invalid:11434")
    checked = []
    monkeypatch.setattr(
        bootstrap.ollama_provider,
        "check_ollama",
        lambda url, model: checked.append((url, model)),
    )

    problems = bootstrap.check_environment(make_project(tmp_path))

    assert problems == []
    assert checked == [("http://ollama.invalid:11434", bootstrap.EMBEDDING_MODEL)]
    assert false_provider.checks == 1


def test_fake_provider_releases_after_tailor_error(tmp_path, monkeypatch, false_provider):
    _install_tailor_doubles(monkeypatch, tmp_path, offer_text=None)

    with pytest.raises(OfferTextNotFoundError):
        bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)
    assert false_provider.released == 1


def test_check_environment_unknown_provider_with_ollama_down(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "otro")
    checked = []

    def down(url, model):
        checked.append(model)
        return "conexión rechazada"

    monkeypatch.setattr(bootstrap.ollama_provider, "check_ollama", down)

    problems = bootstrap.check_environment(make_project(tmp_path))

    assert checked == [bootstrap.EMBEDDING_MODEL]
    assert len(problems) == 2
    assert problems[0].startswith("Proveedor de modelos desconocido: 'otro'")
    assert problems[1].startswith("No se pudo comprobar el modelo de embeddings")


def test_run_daily_unknown_provider_stops_before_browser(tmp_path, fakes, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "otro")
    root = make_project(tmp_path)

    with pytest.raises(UnknownModelProviderError) as caught:
        bootstrap.run_daily(root)

    assert caught.value.name == "otro"
    assert fakes["log"] == []
    assert fakes["connect_args"] is None
    assert fakes["chat_args"] is None
    assert fakes["released"] == []
    assert not (root / "data" / "offer-state.sqlite").exists()


def test_run_tailor_unknown_provider_stops_before_model(tmp_path, monkeypatch):
    state = _install_tailor_doubles(monkeypatch, tmp_path)
    monkeypatch.setenv("MODEL_PROVIDER", "otro")

    with pytest.raises(UnknownModelProviderError):
        bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert state["chats"] == []
    assert state["memory"] is None
    assert state["released"] == []


def test_list_offers_works_with_unknown_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "otro")
    assert bootstrap.list_offers(tmp_path) == []


def test_remote_provider_warns_with_its_recipient_before_the_first_call(
    tmp_path, monkeypatch, false_provider
):
    state = _install_tailor_doubles(monkeypatch, tmp_path, real_model=True)
    false_provider.data_recipient = "Destinatario de prueba"

    with pytest.warns(UserWarning, match="Destinatario de prueba"):
        bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert false_provider.calls == [CvResponse]
    assert state["released"] == []


def test_local_provider_emits_no_data_warning(tmp_path, monkeypatch, false_provider):
    _install_tailor_doubles(monkeypatch, tmp_path, real_model=True)
    false_provider.data_recipient = None

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bootstrap.run_tailor(tmp_path, "42", now=TAILOR_NOW)

    assert not [w for w in caught if "salen de esta máquina" in str(w.message)]
