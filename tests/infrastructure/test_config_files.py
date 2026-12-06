from pathlib import Path

import pytest

from job_helper.domain.criteria import Criteria
from job_helper.infrastructure.config_files import load_criteria, load_profile
from job_helper.shared.errors import InvalidCriteriaError

ROOT = Path(__file__).resolve().parents[2]
CRITERIA_TEMPLATE = ROOT / "templates" / "criteria.example.yaml"
PROFILE_TEMPLATE = ROOT / "templates" / "profile.example.md"


def test_load_templates():
    criteria = load_criteria(CRITERIA_TEMPLATE)
    profile = load_profile(PROFILE_TEMPLATE)

    assert isinstance(criteria, Criteria)
    assert set(criteria.locations) == {"europe", "poland", "spain"}
    assert profile == PROFILE_TEMPLATE.read_text(encoding="utf-8")
    assert profile.strip()


def test_load_profile_reads_utf8(tmp_path):
    path = tmp_path / "profile.md"
    path.write_text("Perfil: ñandú, café, 日本", encoding="utf-8")

    assert load_profile(path) == "Perfil: ñandú, café, 日本"


def test_broken_yaml_raises_invalid_criteria(tmp_path):
    path = tmp_path / "criteria.yaml"
    path.write_text("search: [unclosed\n  key: : :\n", encoding="utf-8")

    with pytest.raises(InvalidCriteriaError) as info:
        load_criteria(path)

    error = info.value
    assert error.code == "INVALID_CRITERIA"
    assert str(path) in str(error)
    assert len(error.details) == 1
    assert error.details[0].field is None
    assert error.details[0].message


def test_invalid_value_raises_invalid_criteria(tmp_path):
    text = CRITERIA_TEMPLATE.read_text(encoding="utf-8")
    path = tmp_path / "criteria.yaml"
    path.write_text(text + "\nunknown_key: 1\n", encoding="utf-8")

    with pytest.raises(InvalidCriteriaError) as info:
        load_criteria(path)

    error = info.value
    assert error.code == "INVALID_CRITERIA"
    assert str(path) in str(error)
    assert any(detail.field == "unknown_key" for detail in error.details)


def test_old_keys_give_invalid_criteria(tmp_path):
    text = CRITERIA_TEMPLATE.read_text(encoding="utf-8")
    path = tmp_path / "criteria.yaml"
    path.write_text(
        text.replace("    company_size: 8\n", "    company_size: 8\n    company_trust: 10\n"),
        encoding="utf-8",
    )

    with pytest.raises(InvalidCriteriaError) as info:
        load_criteria(path)

    assert info.value.code == "INVALID_CRITERIA"
    assert any(detail.field == "rubric.weights.company_trust" for detail in info.value.details)


def test_max_company_pages_gives_invalid_criteria(tmp_path):
    text = CRITERIA_TEMPLATE.read_text(encoding="utf-8")
    path = tmp_path / "criteria.yaml"
    path.write_text(
        text.replace("  max_jobs_opened:", "  max_company_pages: 8\n  max_jobs_opened:", 1),
        encoding="utf-8",
    )

    with pytest.raises(InvalidCriteriaError) as info:
        load_criteria(path)

    assert info.value.code == "INVALID_CRITERIA"
    assert any(detail.field == "limits.max_company_pages" for detail in info.value.details)


def test_empty_file_raises_invalid_criteria(tmp_path):
    path = tmp_path / "criteria.yaml"
    path.write_text("", encoding="utf-8")

    with pytest.raises(InvalidCriteriaError) as info:
        load_criteria(path)

    assert str(path) in str(info.value)


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_criteria(tmp_path / "missing.yaml")
