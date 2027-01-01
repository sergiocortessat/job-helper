"""The delete use case of a CV, with a fake store: each refusal says which one it is."""

from dataclasses import dataclass
from uuid import UUID

import pytest

from job_helper.application.resumes.delete_resume import delete_resume
from job_helper.shared.errors import (
    ResumeChangedError,
    ResumeInUseError,
    ResumeNotFoundError,
)

RESUME_ID = UUID(int=7)
MARKER = "private-marker-4187"


@dataclass(frozen=True)
class Saved:
    id: UUID
    name: str
    version: int


class MemoryStore:
    """A store whose `delete` can lose a race: the item changes or goes before it runs."""

    def __init__(self, saved: Saved | None, *, on_delete=None) -> None:
        self.saved = {saved.id: saved} if saved else {}
        self.on_delete = on_delete
        self.deleted_with: list[int] = []

    def load(self, resume_id):
        return self.saved.get(resume_id)

    def delete(self, resume_id, *, expected_version):
        self.deleted_with.append(expected_version)
        if self.on_delete is not None:
            self.on_delete(self, resume_id)
        current = self.saved.get(resume_id)
        if current is None or current.version != expected_version:
            return False
        del self.saved[resume_id]
        return True


def cv(version: int = 1) -> Saved:
    return Saved(RESUME_ID, MARKER, version)


def test_a_saved_cv_is_deleted_with_its_current_version():
    store = MemoryStore(cv(version=2))

    delete_resume(store, resume_id=RESUME_ID, version=2)

    assert store.load(RESUME_ID) is None
    assert store.deleted_with == [2]


def test_a_missing_cv_is_not_found():
    store = MemoryStore(None)

    with pytest.raises(ResumeNotFoundError) as caught:
        delete_resume(store, resume_id=RESUME_ID, version=1)

    assert caught.value.code == "RESUME_NOT_FOUND"
    assert store.deleted_with == []


def test_an_old_version_is_changed_and_nothing_is_deleted():
    store = MemoryStore(cv(version=2))

    with pytest.raises(ResumeChangedError) as caught:
        delete_resume(store, resume_id=RESUME_ID, version=1)

    assert caught.value.code == "RESUME_CHANGED"
    assert store.load(RESUME_ID) == cv(version=2)
    assert store.deleted_with == []


def test_a_cv_changed_between_the_read_and_the_delete_is_changed():
    def edited_meanwhile(store, resume_id):
        store.saved[resume_id] = cv(version=2)

    store = MemoryStore(cv(version=1), on_delete=edited_meanwhile)

    with pytest.raises(ResumeChangedError) as caught:
        delete_resume(store, resume_id=RESUME_ID, version=1)

    assert caught.value.code == "RESUME_CHANGED"
    assert store.load(RESUME_ID) == cv(version=2)


def test_a_cv_gone_between_the_read_and_the_delete_is_not_found():
    def removed_meanwhile(store, resume_id):
        del store.saved[resume_id]

    store = MemoryStore(cv(version=1), on_delete=removed_meanwhile)

    with pytest.raises(ResumeNotFoundError) as caught:
        delete_resume(store, resume_id=RESUME_ID, version=1)

    assert caught.value.code == "RESUME_NOT_FOUND"


def test_a_store_refusal_for_a_cv_in_use_propagates_and_keeps_the_cv():
    class InUseStore(MemoryStore):
        def delete(self, resume_id, *, expected_version):
            raise ResumeInUseError()

    store = InUseStore(cv(version=1))

    with pytest.raises(ResumeInUseError) as caught:
        delete_resume(store, resume_id=RESUME_ID, version=1)

    assert caught.value.code == "RESUME_IN_USE"
    assert MARKER not in str(caught.value)
    assert store.load(RESUME_ID) == cv(version=1)
