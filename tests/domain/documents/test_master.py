from pathlib import Path

import pytest

from job_helper.domain.documents.master import is_known_id, parse_master

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
MASTER = (FIXTURES / "master_cv.md").read_text(encoding="utf-8")

SKILLS = ("skill-backend",)
IDS = ("proj-alpha", "role-beta")


def test_parse_master_keeps_stable_ids_and_contact():
    master = parse_master(MASTER)

    assert master.name == "Nombre Falso"
    assert master.contact["email"] == "persona@example.com"
    assert master.contact["location"] == "Madrid"
    assert {section.id for section in master.sections} >= set(SKILLS)
    assert [project.id for project in master.projects] == ["proj-alpha"]
    assert {bullet.id for project in master.projects for bullet in project.bullets} == {
        "bullet-alpha"
    }
    assert [role.id for role in master.roles] == ["role-beta"]
    assert {bullet.id for role in master.roles for bullet in role.bullets} == {"bullet-beta"}
    assert set(IDS) <= master.ids


def test_section_ids_and_item_ids_are_separate():
    master = parse_master(MASTER)

    assert {"skill-backend", "skill-tools"} <= master.section_ids
    assert {"proj-alpha", "role-beta", "bullet-alpha", "bullet-beta"} == master.item_ids
    assert master.ids == master.section_ids | master.item_ids


def test_is_known_id_accepts_only_allowed_ids():
    master = parse_master(MASTER)

    for candidate in ("skill-backend", " skill-tools "):
        assert is_known_id(candidate, master.section_ids)
    assert not is_known_id("proj-alpha", master.section_ids)

    for candidate in ("proj-alpha", "role-beta", "bullet-alpha", "bullet-beta"):
        assert is_known_id(candidate, master.item_ids)

    for candidate in ("", "   ", "no-existe", "skill-backend-extra"):
        assert not is_known_id(candidate, master.ids)


def test_parse_master_rejects_duplicate_ids():
    text = "# Nombre\n\n## Skills\n\n<!-- id: a -->\n### Uno\n- x\n\n<!-- id: a -->\n### Dos\n- y\n"

    with pytest.raises(ValueError, match="id repetido"):
        parse_master(text)


def test_parse_master_gives_positional_ids_when_the_master_has_none():
    text = (
        "# Nombre\n\n## Skills\n\n### Uno\n- x\n\n### Dos\ntexto\n\n"
        "## Projects\n\n### Mi Proyecto — Casa\n- Hice algo\n- Otra cosa\n\n"
        "## Experience\n\n### Puesto — Empresa\n- Logro\n"
    )

    master = parse_master(text)

    assert [section.id for section in master.sections] == [
        "section-1",
        "skill-1",
        "skill-2",
        "section-2",
        "section-3",
    ]
    assert [project.id for project in master.projects] == ["project-1"]
    assert [bullet.id for bullet in master.projects[0].bullets] == [
        "project-1-b-1",
        "project-1-b-2",
    ]
    assert master.roles[0].id == "role-1"
    assert master.roles[0].bullets[0].id == "role-1-b-1"
    assert master.projects[0].title == "Mi Proyecto"


def test_parse_master_ignores_horizontal_rules():
    master = parse_master("# Nombre\n\n## Skills\n\n### Uno\ntexto\n\n---\n\n## Fin\n")

    assert "---" not in master.sections[1].text


def test_only_skill_groups_are_selectable_as_skills():
    text = (
        "# Nombre\n\n## Technical Skills\n\n### Backend\nPython\n\n"
        "## Education\n\n### Grado\nUniversidad\n"
    )

    master = parse_master(text)

    assert master.section_ids == {"skill-1"}
    assert {section.title for section in master.sections if not section.is_skill} == {
        "Technical Skills",
        "Education",
        "Grado",
    }
