"""The use cases of the search profiles, with a store kept in memory."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from job_helper.application.profiles.list_search_profiles import list_search_profiles
from job_helper.application.profiles.load_search_profile import load_search_profile
from job_helper.application.profiles.profile_content import (
    DEFAULT_SEARCH_AREAS,
    JobTitleContent,
    SearchProfileContent,
    SearchProfileSummary,
)
from job_helper.application.profiles.revise_search_profile import revise_search_profile
from job_helper.application.profiles.save_search_profile import save_search_profile
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.shared.errors import (
    InvalidSearchProfileError,
    SearchProfileChangedError,
    SearchProfileNameTakenError,
    SearchProfileNotFoundError,
)

FIRST = datetime(2026, 12, 30, 9, tzinfo=UTC)
LATER = datetime(2026, 12, 31, 9, tzinfo=UTC)
RESUME = uuid4()
PROFILE_ID = uuid4()


class MemoryStore:
    """Keeps the profiles in a dict and checks the version as Postgres does."""

    def __init__(self) -> None:
        self.profiles: dict[UUID, SearchProfile] = {}
        self.replace_calls = 0

    def add(self, profile: SearchProfile) -> None:
        if any(p.name.lower() == profile.name.lower() for p in self.profiles.values()):
            raise SearchProfileNameTakenError()
        self.profiles[profile.id] = profile

    def load(self, profile_id: UUID) -> SearchProfile | None:
        return self.profiles.get(profile_id)

    def list(self) -> list[SearchProfile]:
        return sorted(self.profiles.values(), key=lambda p: p.name.lower())

    def replace(self, profile: SearchProfile, *, expected_version: int) -> bool:
        self.replace_calls += 1
        current = self.profiles.get(profile.id)
        if current is None or current.version != expected_version:
            return False
        self.profiles[profile.id] = profile
        return True


class StaleReadStore(MemoryStore):
    """Reads the profile as it was before another edit: the race of two edits."""

    def __init__(self, stale: SearchProfile) -> None:
        super().__init__()
        self.stale = stale

    def load(self, profile_id: UUID) -> SearchProfile | None:
        return self.stale


def content(**changes) -> SearchProfileContent:
    base = SearchProfileContent(
        resume_id=RESUME,
        work_country="ES",
        job_titles=(JobTitleContent("Backend developer", ("Backend engineer",)),),
    )
    return replace(base, **changes)


def save(store: MemoryStore, name: str = "Backend", **changes):
    return save_search_profile(
        store,
        name=name,
        content=content(**changes),
        profile_id=lambda: PROFILE_ID,
        now=lambda: FIRST,
    )


def test_save_starts_at_version_one_and_searches_europe_by_default():
    store = MemoryStore()

    saved = save(store)

    assert saved.version == 1
    assert saved.content.search_areas == DEFAULT_SEARCH_AREAS
    assert saved.content.search_areas.regions == ("europe",)
    assert store.profiles[PROFILE_ID].version == 1


def test_an_invalid_profile_is_not_stored():
    store = MemoryStore()

    with pytest.raises(InvalidSearchProfileError):
        save(store, job_titles=())

    assert store.profiles == {}


def test_two_profiles_can_use_the_same_cv():
    store = MemoryStore()
    save(store, name="Backend")
    save_search_profile(
        store,
        name="Data",
        content=content(),
        profile_id=uuid4,
        now=lambda: FIRST,
    )

    assert {p.resume_id for p in store.profiles.values()} == {RESUME}
    assert len(store.profiles) == 2


def test_a_taken_name_comes_from_the_store():
    store = MemoryStore()
    save(store, name="Backend")

    with pytest.raises(SearchProfileNameTakenError):
        save(store, name="backend")


def test_revise_keeps_the_id_and_the_creation_date_and_adds_one_to_the_version():
    store = MemoryStore()
    save(store)

    revised = revise_search_profile(
        store,
        profile_id=PROFILE_ID,
        version=1,
        name="Backend senior",
        content=content(looking_for="Remote"),
        now=lambda: LATER,
    )

    assert (revised.id, revised.version) == (PROFILE_ID, 2)
    assert revised.created_at == FIRST
    assert revised.updated_at == LATER
    assert revised.content.looking_for == "Remote"


def test_a_revision_from_an_old_version_is_refused_and_changes_nothing():
    store = MemoryStore()
    save(store)
    revise_search_profile(
        store, profile_id=PROFILE_ID, version=1, name="A", content=content(), now=lambda: LATER
    )
    before = store.profiles[PROFILE_ID]

    with pytest.raises(SearchProfileChangedError):
        revise_search_profile(
            store, profile_id=PROFILE_ID, version=1, name="B", content=content(), now=lambda: LATER
        )

    assert store.profiles[PROFILE_ID] == before


def test_of_two_edits_from_the_same_version_only_the_first_is_saved():
    store = MemoryStore()
    save(store)
    stale = store.profiles[PROFILE_ID]
    racing = StaleReadStore(stale)
    racing.profiles[PROFILE_ID] = stale
    revise_search_profile(
        racing, profile_id=PROFILE_ID, version=1, name="First", content=content(), now=lambda: LATER
    )

    with pytest.raises(SearchProfileChangedError):
        revise_search_profile(
            racing,
            profile_id=PROFILE_ID,
            version=1,
            name="Second",
            content=content(),
            now=lambda: LATER,
        )

    assert racing.profiles[PROFILE_ID].name == "First"


def test_a_revision_with_an_invalid_profile_does_not_reach_the_store():
    store = MemoryStore()
    save(store)

    with pytest.raises(InvalidSearchProfileError):
        revise_search_profile(
            store,
            profile_id=PROFILE_ID,
            version=1,
            name="Backend",
            content=content(job_titles=()),
            now=lambda: LATER,
        )

    assert store.replace_calls == 0


def test_an_unknown_profile_is_not_found_on_read_and_on_revise():
    store = MemoryStore()

    with pytest.raises(SearchProfileNotFoundError):
        load_search_profile(store, uuid4())
    with pytest.raises(SearchProfileNotFoundError):
        revise_search_profile(
            store, profile_id=uuid4(), version=1, name="X", content=content(), now=lambda: LATER
        )


def test_the_list_gives_summaries_by_name_without_content():
    store = MemoryStore()
    save(store, name="beta")
    save_search_profile(store, name="Alpha", content=content(), profile_id=uuid4, now=lambda: LATER)

    summaries = list_search_profiles(store)

    assert [s.name for s in summaries] == ["Alpha", "beta"]
    assert all(isinstance(s, SearchProfileSummary) for s in summaries)
    assert summaries[1].updated_at == FIRST
