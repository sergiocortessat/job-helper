from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from job_helper.application.resumes.load_resume import load_resume
from job_helper.application.resumes.preview_resume_import import (
    MAX_FILE_BYTES,
    preview_resume_import,
)
from job_helper.application.resumes.revise_resume import revise_resume
from job_helper.application.resumes.save_resume import save_resume
from job_helper.shared.errors import (
    InvalidResumeFileError,
    ResumeChangedError,
    ResumeNotFoundError,
)

EXAMPLE = Path(__file__).resolve().parents[3] / "templates" / "master_cv.example.md"
CREATED = datetime(2026, 12, 29, 10, tzinfo=UTC)
EDITED = datetime(2026, 12, 30, 10, tzinfo=UTC)
RESUME_ID = UUID(int=1)


class MemoryStore:
    def __init__(self, *, loses_the_race: bool = False) -> None:
        self.saved = {}
        self.loses_the_race = loses_the_race

    def add(self, resume):
        self.saved[resume.id] = resume

    def load(self, resume_id):
        return self.saved.get(resume_id)

    def replace(self, resume, *, expected_version):
        if self.loses_the_race:
            return False
        self.saved[resume.id] = resume
        return True


def example():
    return preview_resume_import(EXAMPLE.read_bytes())


def save(store):
    return save_resume(
        store,
        name="Backend CV",
        content=example(),
        resume_id=lambda: RESUME_ID,
        item_id=lambda kind: f"{kind}-x",
        now=lambda: CREATED,
    )


def revise(store, **changes):
    values = {"resume_id": RESUME_ID, "version": 1, "name": "Backend CV", "content": example()}
    return revise_resume(
        store, **{**values, **changes}, item_id=lambda kind: f"{kind}-x", now=lambda: EDITED
    )


def test_preview_reads_the_example_without_the_empty_headings():
    content = example()

    assert content.full_name == "Irene Valdecasas Mur"
    assert content.contact["title"] == "Backend Developer"
    assert all(section.text for section in content.sections)
    assert [s.id for s in content.sections if s.is_skill] == [
        "skill-languages",
        "skill-cloud",
        "skill-tools",
    ]
    assert [b.id for b in content.roles[1].bullets] == [
        "role-consultora-b-1",
        "role-consultora-b-2",
    ]


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"\xff\xfe\x00", "UTF-8"),
        (b"just some text", "no sections"),
        (b"", "no sections"),
        (b"x" * (MAX_FILE_BYTES + 1), "larger than 1 MB"),
        (b"## Skills\n<!-- id: a -->\n### One\nx\n<!-- id: a -->\n### Two\ny", "same id"),
    ],
)
def test_preview_rejects_a_file_that_is_not_a_cv(data, reason):
    with pytest.raises(InvalidResumeFileError, match=reason) as caught:
        preview_resume_import(data)

    assert caught.value.code == "INVALID_RESUME_FILE"


def test_save_starts_at_version_one():
    store = MemoryStore()

    saved = save(store)

    assert (saved.id, saved.version, saved.created_at) == (RESUME_ID, 1, CREATED)
    assert load_resume(store, RESUME_ID) == saved


def test_revise_moves_the_version_and_the_date():
    store = MemoryStore()
    save(store)

    revised = revise(store, name="Senior CV")

    assert (revised.name, revised.version) == ("Senior CV", 2)
    assert (revised.created_at, revised.updated_at) == (CREATED, EDITED)
    assert revised.content == example()


def test_revise_rejects_an_old_version():
    store = MemoryStore()
    save(store)
    revise(store)

    with pytest.raises(ResumeChangedError) as caught:
        revise(store, version=1)

    assert caught.value.code == "RESUME_CHANGED"
    assert store.saved[RESUME_ID].version == 2


def test_revise_rejects_an_edit_that_loses_the_race():
    store = MemoryStore(loses_the_race=True)
    save(store)

    with pytest.raises(ResumeChangedError):
        revise(store)


def test_a_missing_cv_is_not_found():
    for call in (
        lambda: load_resume(MemoryStore(), uuid4()),
        lambda: revise(MemoryStore()),
    ):
        with pytest.raises(ResumeNotFoundError) as caught:
            call()
        assert caught.value.code == "RESUME_NOT_FOUND"
