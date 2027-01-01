"""Deleting a CV and a search profile with the real database: the version, the foreign key, and
two connections that save and delete at the same moment."""

from dataclasses import replace
from datetime import UTC, datetime
from threading import Thread
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from job_helper.domain.documents.master import (
    MasterBullet,
    MasterCv,
    MasterProject,
    MasterRole,
    MasterSection,
)
from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.domain.resumes.resume import Resume
from job_helper.infrastructure.database.resumes import PostgresResumeStore
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore
from job_helper.shared.errors import InvalidSearchProfileError, ResumeInUseError

NOW = datetime(2026, 12, 30, 9, tzinfo=UTC)
TIME_LIMIT = 10  # seconds: a worker that is still running after this fails the test
CONTENT = MasterCv(
    name="Irene",
    contact={"title": "Developer", "email": "irene@example.com"},
    sections=(MasterSection("skill-1", "Tools", "Git\nDocker", True),),
    projects=(MasterProject("proj", "API", "note", (MasterBullet("b-1", "España"),)),),
    roles=(MasterRole("role", "Dev", "2023", "Company", "Remote", (MasterBullet("b-2", "x"),)),),
)
FILTERS = Filters(
    excluded_title_words=(),
    excluded_description_words=(),
    excluded_technologies=(),
    excluded_seniority=(),
    excluded_companies=(),
    excluded_sectors=(),
    excluded_contract_types=(),
    accepted_languages=(),
    workplace=(),
    max_offer_age_days=None,
)


def cv(resume_id: UUID, name: str = "Backend CV") -> Resume:
    return Resume(resume_id, name, CONTENT, 1, NOW, NOW)


def profile(resume_id: UUID, name: str = "Backend", **changes) -> SearchProfile:
    base = SearchProfile(
        id=uuid4(),
        name=name,
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=resume_id,
        work_country="ES",
        job_titles=(JobTitle("Backend developer", ("Backend engineer",)),),
        filters=replace(FILTERS, accepted_languages=("en",)),
        search_areas=SearchAreas(worldwide=False, regions=("europe",), countries=("PL",)),
        looking_for="Remote Python jobs",
    )
    return replace(base, **changes)


@pytest.fixture
def stores(empty_database):
    return PostgresResumeStore(empty_database), PostgresSearchProfileStore(empty_database)


def run_in_thread(action, outcomes: dict, key: str) -> Thread:
    def work() -> None:
        try:
            outcomes[key] = action()
        except Exception as error:  # the test reads the error below
            outcomes[key] = error

    return Thread(target=work, daemon=True)


def test_the_cv_delete_compares_the_version(stores):
    resumes, _ = stores
    resume_id = uuid4()
    resumes.add(cv(resume_id))

    assert resumes.delete(resume_id, expected_version=2) is False
    assert resumes.load(resume_id) is not None
    assert resumes.delete(resume_id, expected_version=1) is True
    assert resumes.load(resume_id) is None


def test_a_cv_a_profile_uses_stays_and_raises_in_use(stores):
    resumes, profiles = stores
    resume_id = uuid4()
    resumes.add(cv(resume_id, name="Private CV name"))
    saved = profile(resume_id)
    profiles.add(saved)

    with pytest.raises(ResumeInUseError) as caught:
        resumes.delete(resume_id, expected_version=1)

    assert caught.value.code == "RESUME_IN_USE"
    assert caught.value.details == []
    assert "Private CV name" not in str(caught.value)
    assert resumes.load(resume_id) is not None
    assert profiles.load(saved.id) == saved


def test_the_cv_can_be_deleted_after_its_profile_is_deleted(stores):
    resumes, profiles = stores
    resume_id = uuid4()
    resumes.add(cv(resume_id))
    saved = profile(resume_id)
    profiles.add(saved)

    assert profiles.delete(saved.id, expected_version=1) is True

    assert resumes.delete(resume_id, expected_version=1) is True
    assert resumes.load(resume_id) is None


def test_the_cv_can_be_deleted_after_its_profile_gets_another_cv(stores):
    resumes, profiles = stores
    used, other = uuid4(), uuid4()
    resumes.add(cv(used))
    resumes.add(cv(other, name="Other CV"))
    saved = profile(used)
    profiles.add(saved)

    assert profiles.replace(replace(saved, resume_id=other, version=2), expected_version=1)

    assert resumes.delete(used, expected_version=1) is True
    assert resumes.load(other) is not None


def test_a_profile_saved_while_its_cv_is_deleted_keeps_its_cv_profile_first(empty_database, stores):
    """The profile commits first: the CV delete waits for it and then finds it in use."""
    resumes, profiles = stores
    resume_id = uuid4()
    resumes.add(cv(resume_id))
    saved = profile(resume_id)
    outcomes: dict = {}
    with empty_database.connect() as holder:
        transaction = holder.begin()
        # A shared lock on the CV row. The CV delete needs an exclusive one, so it waits for
        # the commit below. A profile save takes a compatible lock, so it goes through.
        holder.execute(text("SELECT id FROM resumes WHERE id = :id FOR SHARE"), {"id": resume_id})
        deleter = run_in_thread(
            lambda: resumes.delete(resume_id, expected_version=1), outcomes, "cv"
        )
        deleter.start()
        profiles.add(saved)
        transaction.commit()
    deleter.join(timeout=TIME_LIMIT)

    assert not deleter.is_alive()
    assert isinstance(outcomes["cv"], ResumeInUseError)
    assert profiles.load(saved.id) == saved
    assert resumes.load(resume_id) is not None


def test_a_profile_saved_while_its_cv_is_deleted_keeps_its_cv_cv_first(empty_database, stores):
    """The CV commits first: the profile save waits for it and then finds no CV."""
    resumes, profiles = stores
    resume_id = uuid4()
    resumes.add(cv(resume_id))
    saved = profile(resume_id)
    outcomes: dict = {}
    with empty_database.connect() as holder:
        transaction = holder.begin()
        # The delete holds the row lock until the commit below. The profile save waits for it.
        holder.execute(text("DELETE FROM resumes WHERE id = :id"), {"id": resume_id})
        saver = run_in_thread(lambda: profiles.add(saved), outcomes, "profile")
        saver.start()
        transaction.commit()
    saver.join(timeout=TIME_LIMIT)

    assert not saver.is_alive()
    assert isinstance(outcomes["profile"], InvalidSearchProfileError)
    assert profiles.load(saved.id) is None
    assert resumes.load(resume_id) is None
