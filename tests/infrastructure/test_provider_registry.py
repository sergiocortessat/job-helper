import ast
from pathlib import Path

import pytest

from job_helper.infrastructure import provider_registry
from job_helper.infrastructure.ollama_provider import OllamaProvider
from job_helper.infrastructure.provider_registry import create_provider
from job_helper.shared.errors import UnknownModelProviderError

INFRA = Path(__file__).resolve().parents[2] / "src" / "job_helper" / "infrastructure"
FORBIDDEN_IN_COMMON = ("ollama_provider", "ollama", "langchain_ollama", "httpx")


@pytest.mark.parametrize("environ", [{}, {"MODEL_PROVIDER": ""}])
def test_default_provider_is_ollama(environ):
    provider = create_provider(environ)

    assert isinstance(provider, OllamaProvider)
    assert provider.base_url == "http://127.0.0.1:11434"
    assert provider.model == "qwen3.5:9b"


def test_ollama_provider_reads_its_variables():
    provider = create_provider(
        {
            "MODEL_PROVIDER": "ollama",
            "OLLAMA_BASE_URL": "http://192.0.2.1:11434",
            "OLLAMA_MODEL": "otro:1b",
        }
    )

    assert (provider.base_url, provider.model) == ("http://192.0.2.1:11434", "otro:1b")


def test_unknown_provider_raises_with_admitted_values():
    with pytest.raises(UnknownModelProviderError) as caught:
        create_provider({"MODEL_PROVIDER": "otro"})

    assert caught.value.name == "otro"
    assert caught.value.available == tuple(provider_registry.PROVIDERS)


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("module", ["model_scorer.py", "model_tailor.py"])
def test_common_modules_do_not_import_a_provider(module):
    imports = _imported_modules(INFRA / module)
    for name in imports:
        parts = name.split(".")
        assert not any(part in FORBIDDEN_IN_COMMON for part in parts), name


def test_claude_is_chosen_by_name_and_builds_the_claude_provider():
    from job_helper.infrastructure.claude_provider import ClaudeProvider

    provider = create_provider({"MODEL_PROVIDER": "claude", "CLAUDE_MODEL": "claude-x"})

    assert isinstance(provider, ClaudeProvider)
    assert provider.model == "claude-x"


def test_claude_without_claude_model_uses_haiku():
    provider = create_provider({"MODEL_PROVIDER": "claude"})
    assert provider.model == "claude-haiku-5-5"


def test_ollama_stays_the_same_with_claude_added():
    default = create_provider({})
    remote = create_provider(
        {"MODEL_PROVIDER": "ollama", "OLLAMA_BASE_URL": "http://192.0.2.1:11434"}
    )

    assert isinstance(default, OllamaProvider)
    assert default.model == "qwen3.5:9b"
    assert default.base_url == "http://127.0.0.1:11434"
    # Sin destinatario remoto: no hay aviso de salida de datos, como hoy.
    assert default.data_recipient is None
    assert remote.data_recipient is None
    assert remote.base_url == "http://192.0.2.1:11434"
