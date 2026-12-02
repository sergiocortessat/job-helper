import pytest

from job_helper.domain.workplace import WORKPLACES, to_workplace


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("remote", "remote"),
        ("Remoto", "remote"),
        ("En  remoto", "remote"),
        ("  teletrabajo ", "remote"),
        ("hybrid", "hybrid"),
        ("HÍBRIDO", "hybrid"),
        ("on_site", "on_site"),
        ("on-site", "on_site"),
        ("on site", "on_site"),
        ("OnSite", "on_site"),
        ("Presencial", "on_site"),
    ],
)
def test_to_workplace_synonyms(text, expected):
    assert to_workplace(text) == expected


@pytest.mark.parametrize("text", ["oficina", "", "   ", "remote work"])
def test_to_workplace_unknown_returns_none(text):
    assert to_workplace(text) is None


def test_canonical_values_translate_to_themselves():
    assert all(to_workplace(value) == value for value in WORKPLACES)
