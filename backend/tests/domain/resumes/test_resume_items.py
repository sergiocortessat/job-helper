from dataclasses import replace
from itertools import count

import pytest

from job_helper.domain.documents.master import (
    MasterBullet,
    MasterCv,
    MasterProject,
    MasterRole,
    MasterSection,
)
from job_helper.domain.resumes.items import accept_new, accept_revision, without_empty_sections
from job_helper.shared.errors import InvalidResumeError

SAVED = MasterCv(
    name="Irene",
    contact={"email": "irene@example.com"},
    sections=(MasterSection("skill-tools", "Tools", "Git", is_skill=True),),
    projects=(MasterProject("proj", "API", "", (MasterBullet("proj-b-1", "Designed it"),)),),
    roles=(
        MasterRole(
            "role",
            "Developer",
            "2023",
            "Company",
            "Remote",
            (MasterBullet("role-b-1", "First"), MasterBullet("role-b-2", "Second")),
        ),
    ),
)


def numbered():
    numbers = count(1)
    return lambda kind: f"{kind}-new-{next(numbers)}"


def with_role_bullets(*bullets: MasterBullet) -> MasterCv:
    return replace(SAVED, roles=(replace(SAVED.roles[0], bullets=bullets),))


def problems(call) -> list[str]:
    with pytest.raises(InvalidResumeError) as caught:
        call()
    assert caught.value.code == "INVALID_RESUME"
    return [detail.field for detail in caught.value.details]


def test_a_new_cv_keeps_the_ids_it_brings():
    assert accept_new(SAVED, numbered()) == SAVED


def test_reordering_and_rewriting_keep_the_ids():
    edited = with_role_bullets(
        MasterBullet("role-b-2", "Second, better"), SAVED.roles[0].bullets[0]
    )

    accepted = accept_revision(edited, SAVED, numbered())

    assert [b.id for b in accepted.roles[0].bullets] == ["role-b-2", "role-b-1"]
    assert accepted.roles[0].bullets[0].text == "Second, better"


def test_a_bullet_keeps_its_id_when_it_moves_to_another_item():
    first, second = SAVED.roles[0].bullets
    edited = replace(
        with_role_bullets(second),
        projects=(replace(SAVED.projects[0], bullets=(*SAVED.projects[0].bullets, first)),),
    )

    accepted = accept_revision(edited, SAVED, numbered())

    assert [b.id for b in accepted.projects[0].bullets] == ["proj-b-1", "role-b-1"]


def test_each_new_item_gets_its_own_id():
    blank = MasterBullet("", "Third")
    edited = MasterCv(
        name="Irene",
        contact={},
        sections=(MasterSection("", "Languages", "SQL", True), MasterSection("", "About", "Me")),
        projects=(MasterProject("", "New", "", (blank,)),),
        roles=(MasterRole("", "New", "", "", "", (blank, blank)),),
    )

    accepted = accept_revision(edited, SAVED, numbered())

    ids = accepted.all_id_list()
    assert len(set(ids)) == len(ids) == 7
    assert [s.id.split("-")[0] for s in accepted.sections] == ["skill", "section"]


def test_a_new_id_never_repeats_one_in_use_or_just_deleted():
    candidates = iter(["role-b-1", "role-b-2", "free"])

    accepted = accept_revision(
        with_role_bullets(SAVED.roles[0].bullets[1], MasterBullet("", "New")),
        SAVED,
        lambda _kind: next(candidates),
    )

    assert [b.id for b in accepted.roles[0].bullets] == ["role-b-2", "free"]


def test_rejects_an_id_the_saved_cv_does_not_have():
    edited = with_role_bullets(MasterBullet("role-b-9", "Text"))

    assert problems(lambda: accept_revision(edited, SAVED, numbered())) == ["roles.0.bullets.0.id"]


def test_rejects_an_id_of_another_kind_of_item():
    edited = with_role_bullets(MasterBullet("proj", "Text"))

    assert "roles.0.bullets.0.id" in problems(lambda: accept_revision(edited, SAVED, numbered()))


def test_rejects_a_repeated_id():
    bullet = SAVED.roles[0].bullets[0]

    for call in (
        lambda: accept_new(with_role_bullets(bullet, bullet), numbered()),
        lambda: accept_revision(with_role_bullets(bullet, bullet), SAVED, numbered()),
    ):
        assert problems(call) == ["roles.0.bullets.1.id"]


@pytest.mark.parametrize("item_id", ["with space", "ñ", "a" * 101, "<!--"])
def test_rejects_an_id_with_another_format(item_id):
    edited = with_role_bullets(MasterBullet(item_id, "Text"))

    assert problems(lambda: accept_new(edited, numbered())) == ["roles.0.bullets.0.id"]


def test_reports_every_empty_text_at_once():
    edited = MasterCv(
        name=" ",
        contact={"": "x"},
        sections=(MasterSection("", "", "text"),),
        projects=(MasterProject("", " ", "", ()),),
        roles=(MasterRole("", "", "", "", "", (MasterBullet("", ""),)),),
    )

    assert problems(lambda: accept_new(edited, numbered())) == [
        "full_name",
        "contact",
        "sections.0.title",
        "projects.0.title",
        "roles.0.title",
        "roles.0.bullets.0.text",
    ]


def test_drops_only_the_sections_without_text():
    heading = MasterSection("section-1", "Projects", "")

    cleaned = without_empty_sections(replace(SAVED, sections=(heading, *SAVED.sections)))

    assert cleaned == SAVED
