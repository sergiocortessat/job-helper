"""Fictional offers, profiles and evaluations for the offer tests. No value here is real."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import Engine, text

from job_helper.domain.offers.offer import Evaluation, Offer, OfferSource
from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore

NOW = datetime(2027, 1, 1, 9, tzinfo=UTC)
LATER = datetime(2027, 1, 2, 9, tzinfo=UTC)
NO_FILTERS = Filters(
    excluded_title_words=(),
    excluded_description_words=(),
    excluded_technologies=(),
    excluded_seniority=(),
    excluded_companies=(),
    excluded_sectors=(),
    excluded_contract_types=(),
    accepted_languages=("en",),
    workplace=(),
    max_offer_age_days=30,
)


def make_source(external_id: str = "job-1", source: str = "example-board", **changes):
    base = OfferSource(
        source=source,
        external_id=external_id,
        page_url=f"https://jobs.example.test/{external_id}",
        apply_url=None,
    )
    return replace(base, **changes)


def make_offer(**changes) -> Offer:
    """A fictional offer with only a title and one source, as a source can give it."""
    base = Offer(
        id=uuid4(),
        title="Backend engineer",
        company=None,
        worldwide=False,
        regions=("europe",),
        countries=(),
        workplace="remote",
        description=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        seniority=None,
        contract_type=None,
        posted_on=None,
        closes_on=None,
        added_at=NOW,
        status="new",
        status_changed_at=NOW,
        sources=(make_source(str(uuid4())),),
    )
    return replace(base, **changes)


def make_evaluation(offer_id: UUID, profile_id: UUID, **changes) -> Evaluation:
    base = Evaluation(
        offer_id=offer_id,
        profile_id=profile_id,
        passed=True,
        excluded_rule=None,
        notices=(),
    )
    return replace(base, **changes)


def add_cv(engine: Engine) -> UUID:
    cv = uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO resumes (id, name, content, version, created_at, updated_at) "
                "VALUES (:id, :name, '{}', 1, now(), now())"
            ),
            {"id": cv, "name": f"CV {cv}"},
        )
    return cv


def add_profile(engine: Engine, name: str = "Backend") -> SearchProfile:
    profile = SearchProfile(
        id=uuid4(),
        name=name,
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=add_cv(engine),
        work_country="ES",
        job_titles=(JobTitle("Backend developer", ()),),
        filters=NO_FILTERS,
        search_areas=SearchAreas(worldwide=False, regions=("europe",), countries=()),
        looking_for="Remote Python jobs",
    )
    PostgresSearchProfileStore(engine).add(profile)
    return profile


def count_rows(engine: Engine, table: str) -> int:
    with engine.connect() as connection:
        return connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
