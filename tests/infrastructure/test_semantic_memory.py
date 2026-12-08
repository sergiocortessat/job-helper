import os
from datetime import UTC, datetime
from typing import Any

import pytest

from job_helper.application.daily_steps import similar_marked_offers
from job_helper.application.offer_results import RelatedOffer
from job_helper.domain.models import JobPosting
from job_helper.infrastructure.semantic_memory import (
    EMBEDDING_MODEL,
    MAX_DESCRIPTION_CHARS,
    USER_ID,
    Mem0SemanticMemory,
)
from job_helper.shared.errors import SemanticMemoryError

SAVED_AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def make_posting(job_id: str = "1", description: str | None = "Trabajo de datos") -> JobPosting:
    return JobPosting(
        job_id=job_id,
        title="Ingeniero de datos",
        company="Acme",
        location="Madrid",
        workplace="remote",
        description=description,
        is_repost=False,
        url=f"https://example.test/jobs/{job_id}",
    )


class FakeClient:
    def __init__(self, search_results: list[dict[str, Any]] | None = None) -> None:
        self.search_results = search_results or []
        self.calls: list[tuple[str, tuple, dict]] = []
        self.stored: list[dict[str, Any]] = []
        self.error: Exception | None = None

    def _record(self, name: str, args: tuple, kwargs: dict) -> None:
        self.calls.append((name, args, kwargs))
        if self.error:
            raise self.error

    def add(self, *args, **kwargs):
        self._record("add", args, kwargs)

    def search(self, *args, **kwargs):
        self._record("search", args, kwargs)
        return {"results": self.search_results}

    def get_all(self, *args, **kwargs):
        self._record("get_all", args, kwargs)
        return {"results": self.stored}

    def update(self, *args, **kwargs):
        self._record("update", args, kwargs)

    def delete(self, *args, **kwargs):
        self._record("delete", args, kwargs)

    def named(self, name: str) -> list[tuple[tuple, dict]]:
        return [(a, k) for n, a, k in self.calls if n == name]


def hit(job_id: str, state: str, score: float, title: str = "Otro", company: str = "Beta") -> dict:
    return {
        "id": f"mem-{job_id}",
        "memory": f"{title}\n{company}\ndescripción",
        "score": score,
        "metadata": {"job_id": job_id, "state": state},
    }


def make_memory(tmp_path, client: FakeClient) -> Mem0SemanticMemory:
    return Mem0SemanticMemory(
        tmp_path / "mem0", "http://localhost:11434", "llm", client_factory=lambda: client
    )


def test_add_uses_infer_false_and_metadata(tmp_path):
    client = FakeClient()
    long_description = "x" * (MAX_DESCRIPTION_CHARS + 500)
    make_memory(tmp_path, client).add(
        make_posting(description=long_description), "scored", SAVED_AT
    )

    ((args, kwargs),) = client.named("add")
    assert args[0].split("\n")[:2] == ["Ingeniero de datos", "Acme"]
    assert len(args[0].split("\n")[2]) == MAX_DESCRIPTION_CHARS
    assert kwargs["infer"] is False
    assert kwargs["user_id"] == USER_ID
    assert kwargs["metadata"] == {
        "job_id": "1",
        "state": "scored",
        "saved_at": SAVED_AT.isoformat(),
    }


def test_similar_passes_states_limit_and_threshold_to_mem0(tmp_path):
    client = FakeClient([hit("2", "applied", 0.9)])
    make_memory(tmp_path, client).similar(
        make_posting(), states=("applied", "rejected"), limit=3, threshold=0.7
    )

    ((args, kwargs),) = client.named("search")
    assert args[0].split("\n")[:2] == ["Ingeniero de datos", "Acme"]
    assert kwargs["top_k"] == 3
    assert kwargs["filters"] == {"user_id": USER_ID, "state": {"in": ["applied", "rejected"]}}
    assert kwargs["threshold"] == 0.7


def test_similar_returns_mem0_results_unchanged(tmp_path):
    client = FakeClient(
        [
            hit("2", "applied", 0.8, title="Dos"),
            hit("1", "applied", 0.99),
            hit("3", "rejected", 0.95, title="Tres"),
            hit("4", "applied", 0.75),
            hit("5", "applied", 0.71),
        ]
    )
    result = make_memory(tmp_path, client).similar(
        make_posting("1"), states=("applied", "rejected"), limit=2, threshold=0.7
    )

    assert [offer.job_id for offer in result] == ["2", "1", "3", "4", "5"]
    assert result[0] == RelatedOffer("2", "Dos", "Beta", "applied", 0.8)
    assert result[2] == RelatedOffer("3", "Tres", "Beta", "rejected", 0.95)


def test_similar_maps_any_state(tmp_path):
    client = FakeClient([hit("2", "scored", 0.9)])
    result = make_memory(tmp_path, client).similar(
        make_posting(), states=("scored",), limit=3, threshold=0.7
    )

    assert [offer.state for offer in result] == ["scored"]


def test_similar_marked_offers_searches_mem0_as_before(tmp_path):
    client = FakeClient([hit("2", "applied", 0.9)])
    found = similar_marked_offers(make_posting(), make_memory(tmp_path, client))

    ((_, kwargs),) = client.named("search")
    assert kwargs["top_k"] == 4
    assert kwargs["filters"] == {"user_id": USER_ID, "state": {"in": ["applied", "rejected"]}}
    assert kwargs["threshold"] == 0.8
    assert [offer.job_id for offer in found] == ["2"]


def test_set_state_updates_metadata(tmp_path):
    client = FakeClient()
    client.stored = [{"id": "mem-1"}]
    assert make_memory(tmp_path, client).set_state("1", "applied") is True

    ((_, kwargs),) = client.named("get_all")
    assert kwargs["filters"] == {"user_id": USER_ID, "job_id": "1"}
    assert client.named("update") == [(("mem-1",), {"metadata": {"state": "applied"}})]
    assert client.named("add") == []
    assert client.named("delete") == []


def test_set_state_missing_returns_false(tmp_path):
    client = FakeClient()
    assert make_memory(tmp_path, client).set_state("9", "applied") is False
    assert client.named("update") == []


def test_remove_by_job_id(tmp_path):
    client = FakeClient()
    client.stored = [{"id": "mem-1"}]
    memory = make_memory(tmp_path, client)
    assert memory.remove("1") is True
    assert client.named("delete") == [(("mem-1",), {})]

    client.stored = []
    assert memory.remove("1") is False


@pytest.mark.parametrize("operation", ["add", "similar", "set_state", "remove"])
def test_client_error_becomes_semantic_memory_error(tmp_path, operation):
    client = FakeClient()
    client.error = RuntimeError("qdrant bloqueado")
    memory = make_memory(tmp_path, client)
    calls = {
        "add": lambda: memory.add(make_posting(), "scored", SAVED_AT),
        "similar": lambda: memory.similar(
            make_posting(), states=("applied",), limit=3, threshold=0.7
        ),
        "set_state": lambda: memory.set_state("1", "applied"),
        "remove": lambda: memory.remove("1"),
    }
    with pytest.raises(SemanticMemoryError) as info:
        calls[operation]()
    assert isinstance(info.value.__cause__, RuntimeError)
    assert "qdrant bloqueado" in str(info.value)


def test_factory_failure_becomes_semantic_memory_error(tmp_path):
    def broken() -> Any:
        raise OSError("no abre")

    memory = Mem0SemanticMemory(tmp_path, "http://x", "llm", client_factory=broken)
    with pytest.raises(SemanticMemoryError):
        memory.remove("1")


def test_client_is_created_lazily_once(tmp_path):
    created: list[FakeClient] = []

    def factory() -> FakeClient:
        created.append(FakeClient())
        return created[0]

    memory = Mem0SemanticMemory(tmp_path, "http://x", "llm", client_factory=factory)
    assert created == []
    memory.remove("1")
    memory.remove("2")
    assert len(created) == 1


def test_create_client_builds_local_config(tmp_path, monkeypatch):
    import sys
    import types

    captured: dict[str, Any] = {}

    class FakeMemory:
        @staticmethod
        def from_config(config: dict) -> str:
            captured.update(config)
            return "client"

    fake_module = types.ModuleType("mem0")
    fake_module.Memory = FakeMemory  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "mem0", fake_module)
    monkeypatch.delenv("MEM0_TELEMETRY", raising=False)
    monkeypatch.delenv("MEM0_DIR", raising=False)

    data_dir = tmp_path / "mem0"
    memory = Mem0SemanticMemory(data_dir, "http://localhost:11434", "mi-llm")
    assert memory._get_client() == "client"

    assert captured["vector_store"]["provider"] == "qdrant"
    assert captured["vector_store"]["config"]["path"] == str(data_dir / "qdrant")
    assert captured["vector_store"]["config"]["embedding_model_dims"] == 768
    assert captured["embedder"]["config"]["model"] == EMBEDDING_MODEL
    assert captured["embedder"]["config"]["ollama_base_url"] == "http://localhost:11434"
    assert captured["llm"]["config"]["model"] == "mi-llm"
    assert captured["history_db_path"] == str(data_dir / "history.db")
    assert os.environ["MEM0_TELEMETRY"] == "False"
    assert os.environ["MEM0_DIR"] == str(data_dir)
    monkeypatch.delenv("MEM0_TELEMETRY")
    monkeypatch.delenv("MEM0_DIR")


class FakeCloseable:
    def __init__(self, log: list[str], name: str, error: Exception | None = None) -> None:
        self.log = log
        self.name = name
        self.error = error

    def close(self) -> None:
        self.log.append(self.name)
        if self.error:
            raise self.error


class FakeClosingClient(FakeClient):
    def __init__(self, log: list[str], qdrant_error=None, memory_error=None) -> None:
        super().__init__()
        self._memory = FakeCloseable(log, "memory", memory_error)
        self.vector_store = type("Store", (), {})()
        self.vector_store.client = FakeCloseable(log, "qdrant", qdrant_error)

    def close(self) -> None:
        self._memory.close()


def test_close_closes_qdrant_and_memory_once(tmp_path):
    log: list[str] = []
    created: list[FakeClosingClient] = []

    def factory():
        created.append(FakeClosingClient(log))
        return created[-1]

    memory = Mem0SemanticMemory(tmp_path / "mem0", "http://x", "llm", client_factory=factory)
    memory.add(make_posting(), "scored", SAVED_AT)
    memory.close()
    memory.close()

    assert sorted(log) == ["memory", "qdrant"]
    memory.add(make_posting(), "scored", SAVED_AT)
    assert len(created) == 2


def test_close_without_client_is_noop(tmp_path):
    calls: list[int] = []
    memory = Mem0SemanticMemory(
        tmp_path / "mem0", "http://x", "llm", client_factory=lambda: calls.append(1)
    )
    memory.close()

    assert calls == []
    assert not (tmp_path / "mem0").exists()


def test_close_error_is_swallowed(tmp_path):
    log: list[str] = []
    client = FakeClosingClient(log, qdrant_error=RuntimeError("q"), memory_error=OSError("m"))
    memory = make_memory(tmp_path, client)
    memory.set_state("1", "applied")
    memory.close()

    assert sorted(log) == ["memory", "qdrant"]


def test_client_creation_sets_mem0_logger_to_error(tmp_path, monkeypatch):
    import logging
    import sys
    import types

    monkeypatch.setenv("MEM0_TELEMETRY", "True")
    monkeypatch.setenv("MEM0_DIR", "x")
    logger = logging.getLogger("mem0")
    monkeypatch.setattr(logger, "level", logging.WARNING)
    seen: list[int] = []

    class FakeMemory:
        @classmethod
        def from_config(cls, config):
            seen.append(logger.level)
            return object()

    fake_module = types.ModuleType("mem0")
    fake_module.Memory = FakeMemory
    monkeypatch.setitem(sys.modules, "mem0", fake_module)

    Mem0SemanticMemory(tmp_path / "mem0", "http://x", "llm")._get_client()

    assert seen == [logging.ERROR]


def _own_copy(job_id: str = "1", memory: str = "Ingeniero de datos\nAcme\ndescripción") -> dict:
    return {"id": f"mem-{job_id}", "memory": memory, "metadata": {"job_id": job_id}}


def test_similar_to_searches_without_threshold(tmp_path):
    client = FakeClient([hit("2", "applied", 0.4)])
    client.stored = [_own_copy("1")]
    make_memory(tmp_path, client).similar_to("1", limit=3)

    ((get_args, get_kwargs),) = client.named("get_all")
    assert get_kwargs["filters"] == {"user_id": USER_ID, "job_id": "1"}
    ((args, kwargs),) = client.named("search")
    assert args == ("Ingeniero de datos\nAcme\ndescripción",)
    assert kwargs["threshold"] == 0.0
    assert kwargs["filters"] == {"user_id": USER_ID}
    assert kwargs["top_k"] == 3 + 1


def test_similar_to_does_not_filter_by_state(tmp_path):
    client = FakeClient(
        [hit("2", "applied", 0.9), hit("3", "rejected", 0.8), hit("4", "seen", 0.7)]
    )
    client.stored = [_own_copy("1")]
    result = make_memory(tmp_path, client).similar_to("1", limit=5)

    ((_, kwargs),) = client.named("search")
    assert "state" not in kwargs["filters"]
    assert [offer.state for offer in result] == ["applied", "rejected", "seen"]


def test_similar_to_respects_limit(tmp_path):
    client = FakeClient([hit(str(n), "applied", 1 - n / 10) for n in range(2, 8)])
    client.stored = [_own_copy("1")]
    result = make_memory(tmp_path, client).similar_to("1", limit=2)

    assert [offer.job_id for offer in result] == ["2", "3"]


def test_similar_to_excludes_own_offer_and_sorts(tmp_path):
    client = FakeClient(
        [
            hit("2", "applied", 0.5, title="Dos", company="Beta"),
            hit("1", "applied", 0.99),
            hit("3", "rejected", 0.9, title="Tres"),
        ]
    )
    client.stored = [_own_copy("1")]
    result = make_memory(tmp_path, client).similar_to("1", limit=5)

    assert [offer.job_id for offer in result] == ["3", "2"]
    assert result[0].title == "Tres"
    assert result[0].company == "Beta"
    assert result[0].state == "rejected"
    assert result[0].score == 0.9


def test_similar_to_returns_none_when_missing(tmp_path):
    client = FakeClient()
    assert make_memory(tmp_path, client).similar_to("9", limit=3) is None
    assert client.named("search") == []


def test_similar_to_returns_empty_list_when_alone(tmp_path):
    client = FakeClient([hit("1", "applied", 0.99)])
    client.stored = [_own_copy("1")]
    assert make_memory(tmp_path, client).similar_to("1", limit=3) == []


def test_similar_to_excludes_duplicate_copies(tmp_path):
    client = FakeClient(
        [
            hit("1", "applied", 0.99),
            hit("1", "applied", 0.98),
            hit("2", "applied", 0.6),
            hit("3", "applied", 0.5),
        ]
    )
    client.stored = [_own_copy("1"), _own_copy("1")]
    result = make_memory(tmp_path, client).similar_to("1", limit=2)

    ((_, kwargs),) = client.named("search")
    assert kwargs["top_k"] == 2 + 2
    assert [offer.job_id for offer in result] == ["2", "3"]


def test_similar_to_wraps_failures(tmp_path):
    client = FakeClient()
    client.error = RuntimeError("qdrant bloqueado")
    with pytest.raises(SemanticMemoryError, match="qdrant bloqueado"):
        make_memory(tmp_path, client).similar_to("1", limit=3)
