"""The delete use case of a search profile, with a fake store: each refusal says which one it is."""

from dataclasses import dataclass
from uuid import UUID

import pytest

from job_helper.application.profiles.delete_search_profile import delete_search_profile
from job_helper.shared.errors import SearchProfileChangedError, SearchProfileNotFoundError

PROFILE_ID = UUID(int=9)
MARKER = "private-marker-5230"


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

    def load(self, profile_id):
        return self.saved.get(profile_id)

    def delete(self, profile_id, *, expected_version):
        self.deleted_with.append(expected_version)
        if self.on_delete is not None:
            self.on_delete(self, profile_id)
        current = self.saved.get(profile_id)
        if current is None or current.version != expected_version:
            return False
        del self.saved[profile_id]
        return True


def profile(version: int = 1) -> Saved:
    return Saved(PROFILE_ID, MARKER, version)


def test_a_saved_profile_is_deleted_with_its_current_version():
    store = MemoryStore(profile(version=3))

    delete_search_profile(store, profile_id=PROFILE_ID, version=3)

    assert store.load(PROFILE_ID) is None
    assert store.deleted_with == [3]


def test_a_missing_profile_is_not_found():
    store = MemoryStore(None)

    with pytest.raises(SearchProfileNotFoundError) as caught:
        delete_search_profile(store, profile_id=PROFILE_ID, version=1)

    assert caught.value.code == "SEARCH_PROFILE_NOT_FOUND"
    assert store.deleted_with == []


def test_an_old_version_is_changed_and_nothing_is_deleted():
    store = MemoryStore(profile(version=2))

    with pytest.raises(SearchProfileChangedError) as caught:
        delete_search_profile(store, profile_id=PROFILE_ID, version=1)

    assert caught.value.code == "SEARCH_PROFILE_CHANGED"
    assert store.load(PROFILE_ID) == profile(version=2)
    assert store.deleted_with == []


def test_a_profile_changed_between_the_read_and_the_delete_is_changed():
    def edited_meanwhile(store, profile_id):
        store.saved[profile_id] = profile(version=2)

    store = MemoryStore(profile(version=1), on_delete=edited_meanwhile)

    with pytest.raises(SearchProfileChangedError) as caught:
        delete_search_profile(store, profile_id=PROFILE_ID, version=1)

    assert caught.value.code == "SEARCH_PROFILE_CHANGED"
    assert store.load(PROFILE_ID) == profile(version=2)


def test_a_profile_gone_between_the_read_and_the_delete_is_not_found():
    def removed_meanwhile(store, profile_id):
        del store.saved[profile_id]

    store = MemoryStore(profile(version=1), on_delete=removed_meanwhile)

    with pytest.raises(SearchProfileNotFoundError) as caught:
        delete_search_profile(store, profile_id=PROFILE_ID, version=1)

    assert caught.value.code == "SEARCH_PROFILE_NOT_FOUND"
    assert MARKER not in str(caught.value)
