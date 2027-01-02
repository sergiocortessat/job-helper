"""Tables of the offers, their sources and their evaluations, and their repository."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
    Numeric,
    Select,
    Text,
    and_,
    func,
    or_,
    select,
    tuple_,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from job_helper.application.offers.offer_content import OfferSummary
from job_helper.domain.offers.grouping import SavedAd
from job_helper.domain.offers.offer import (
    OFFER_STATUSES,
    SALARY_PERIODS,
    CopyDetails,
    Evaluation,
    Offer,
    OfferSource,
    OfferStatus,
    is_closed,
)
from job_helper.domain.profiles.rules import REGIONS
from job_helper.domain.search.duplicates import JoinedOffer, comparison_key
from job_helper.domain.search.location import covered_countries
from job_helper.domain.workplace import WORKPLACES
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.search_profiles import SearchProfileRow
from job_helper.infrastructure.database.transaction import transaction


def _quoted(codes: Sequence[str]) -> str:
    """The fixed codes of the project as a SQL list. Never used with data from outside."""
    return ", ".join(f"'{code}'" for code in codes)


# One value is never NULL or longer than two letters, so the joined texts tell them apart.
_COUNTRIES_ARE_CODES = (
    "array_to_string(countries, ',', '?') ~ '^([A-Z]{2}(,[A-Z]{2})*)?$' "
    "AND length(array_to_string(countries, '', '?')) = 2 * cardinality(countries)"
)

# The columns of a link that hold what it says about the offer. All NULL while unknown.
_LINK_DETAIL_COLUMNS = ("worldwide", "regions", "countries", "description", "closes_on")

# The key of the lock that a batch of a search, the recheck, a mark of several offers and a
# mark for a profile take before anything else. Each can lock many offers, in orders that can
# differ, and without it Postgres would cut one of two that wait for each other. Any fixed
# number works.
_MANY_OFFERS_LOCK = 7_301_001


def _lock_many_offers(session: Session) -> None:
    """Wait for the others that lock many offers. Released when the transaction ends."""
    session.execute(select(func.pg_advisory_xact_lock(_MANY_OFFERS_LOCK)))


class OfferRow(Base):
    """One saved offer. A detail the source did not give is NULL, never a blank text."""

    __tablename__ = "offers"
    __table_args__ = (
        CheckConstraint(r"title ~ '\S'", name="title_not_blank"),
        CheckConstraint(r"company ~ '\S'", name="company_not_blank"),
        CheckConstraint(r"description ~ '\S'", name="description_not_blank"),
        CheckConstraint(r"seniority ~ '\S'", name="seniority_not_blank"),
        CheckConstraint(r"contract_type ~ '\S'", name="contract_type_not_blank"),
        # In Postgres, NaN is greater than any number, so `>= 0` alone would accept it.
        CheckConstraint("salary_min >= 0 AND salary_min <> 'NaN'", name="salary_min_is_amount"),
        CheckConstraint("salary_max >= 0 AND salary_max <> 'NaN'", name="salary_max_is_amount"),
        CheckConstraint("salary_min <= salary_max", name="salary_min_not_over_max"),
        CheckConstraint("salary_currency ~ '^[A-Z]{3}$'", name="salary_currency_is_code"),
        CheckConstraint(
            f"salary_period IN ({_quoted(SALARY_PERIODS)})", name="salary_period_is_known"
        ),
        CheckConstraint(f"status IN ({_quoted(OFFER_STATUSES)})", name="status_is_known"),
        CheckConstraint(f"workplace IN ({_quoted(WORKPLACES)})", name="workplace_is_known"),
        CheckConstraint(f"regions <@ ARRAY[{_quoted(REGIONS)}]", name="regions_are_known"),
        CheckConstraint(_COUNTRIES_ARE_CODES, name="countries_are_codes"),
        CheckConstraint(
            "NOT worldwide OR (cardinality(regions) = 0 AND cardinality(countries) = 0)",
            name="worldwide_has_no_places",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    company: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    worldwide: Mapped[bool]
    regions: Mapped[list[str]] = mapped_column(ARRAY(Text))
    countries: Mapped[list[str]] = mapped_column(ARRAY(Text))
    workplace: Mapped[str | None] = mapped_column(Text)
    seniority: Mapped[str | None] = mapped_column(Text)
    contract_type: Mapped[str | None] = mapped_column(Text)
    salary_min: Mapped[float | None] = mapped_column(Numeric(12, 2, asdecimal=False))
    salary_max: Mapped[float | None] = mapped_column(Numeric(12, 2, asdecimal=False))
    salary_currency: Mapped[str | None] = mapped_column(Text)
    salary_period: Mapped[str | None] = mapped_column(Text)
    posted_on: Mapped[date | None]
    closes_on: Mapped[date | None]
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text)
    status_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The title and company as all the copies of an offer write them. See `comparison_key`.
    # Not unique: two saved offers can end up with the same one.
    duplicate_key: Mapped[str | None] = mapped_column(Text, index=True)


class OfferSourceRow(Base):
    """One place an offer was found. A source has each of its ids only once."""

    __tablename__ = "offer_sources"
    __table_args__ = (
        CheckConstraint(r"source ~ '\S'", name="source_not_blank"),
        CheckConstraint(r"external_id ~ '\S'", name="external_id_not_blank"),
        CheckConstraint("page_url ~* '^https?://'", name="page_url_is_web_link"),
        CheckConstraint("apply_url ~* '^https?://'", name="apply_url_is_web_link"),
        CheckConstraint(
            "num_nulls(worldwide, regions, countries) IN (0, 3)", name="places_known_together"
        ),
        CheckConstraint(
            "worldwide IS NOT NULL OR (description IS NULL AND closes_on IS NULL)",
            name="unknown_has_no_details",
        ),
        CheckConstraint(f"regions <@ ARRAY[{_quoted(REGIONS)}]", name="regions_are_known"),
        CheckConstraint(_COUNTRIES_ARE_CODES, name="countries_are_codes"),
        CheckConstraint(
            "NOT worldwide OR (cardinality(regions) = 0 AND cardinality(countries) = 0)",
            name="worldwide_has_no_places",
        ),
        CheckConstraint(r"description ~ '\S'", name="description_not_blank"),
    )

    source: Mapped[str] = mapped_column(Text, primary_key=True)
    external_id: Mapped[str] = mapped_column(Text, primary_key=True)
    offer_id: Mapped[UUID] = mapped_column(ForeignKey(OfferRow.id, ondelete="CASCADE"), index=True)
    page_url: Mapped[str] = mapped_column(Text)
    apply_url: Mapped[str | None] = mapped_column(Text)
    worldwide: Mapped[bool | None]
    regions: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    countries: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    description: Mapped[str | None] = mapped_column(Text)
    closes_on: Mapped[date | None]


class EvaluationRow(Base):
    """What the filters of one profile say about one offer. It goes away with either of them."""

    __tablename__ = "evaluations"
    __table_args__ = (
        CheckConstraint("passed = (excluded_rule IS NULL)", name="rule_only_when_not_passed"),
        CheckConstraint(r"excluded_rule ~ '\S'", name="excluded_rule_not_blank"),
        CheckConstraint(
            "array_position(notices, NULL) IS NULL AND array_position(notices, '') IS NULL",
            name="notices_not_empty",
        ),
    )

    offer_id: Mapped[UUID] = mapped_column(
        ForeignKey(OfferRow.id, ondelete="CASCADE"), primary_key=True
    )
    profile_id: Mapped[UUID] = mapped_column(
        ForeignKey(SearchProfileRow.id, ondelete="CASCADE"), primary_key=True, index=True
    )
    passed: Mapped[bool]
    excluded_rule: Mapped[str | None] = mapped_column(Text)
    notices: Mapped[list[str]] = mapped_column(ARRAY(Text))


class PostgresOfferBatchWriter:
    """Implements `OfferBatchWriter` in the transaction of the session it receives."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_profile(self, profile_id: UUID) -> bool:
        # FOR KEY SHARE: a delete of the profile waits and an edit does not.
        statement = (
            select(SearchProfileRow.id)
            .where(SearchProfileRow.id == profile_id)
            .with_for_update(read=True, key_share=True)
        )
        return self._session.scalar(statement) is not None

    def find_copy(self, found: JoinedOffer) -> Offer | None:
        row = self._find_by_source(found) or self._find_by_key(found)
        if row is None:
            return None
        return _to_offer(row, self._session.scalars(_sources_of(row.id)).all())

    def _find_by_source(self, found: JoinedOffer) -> OfferRow | None:
        ids = [(source.source, source.external_id) for source in found.sources]
        statement = (
            select(OfferRow)
            .join(OfferSourceRow, OfferSourceRow.offer_id == OfferRow.id)
            .where(tuple_(OfferSourceRow.source, OfferSourceRow.external_id).in_(ids))
        )
        return self._lock_oldest(statement)

    def _find_by_key(self, found: JoinedOffer) -> OfferRow | None:
        key = comparison_key(found.offer.title, found.offer.company)
        if key is None:
            return None
        return self._lock_oldest(select(OfferRow).where(OfferRow.duplicate_key == key))

    def _lock_oldest(self, statement: Select[tuple[OfferRow]]) -> OfferRow | None:
        """The first saved of the offers, locked so that a mark waits for this transaction."""
        return self._session.scalar(
            statement.order_by(OfferRow.added_at, OfferRow.id).limit(1).with_for_update(of=OfferRow)
        )

    def passed(self, offer_id: UUID, profile_id: UUID) -> bool | None:
        statement = select(EvaluationRow.passed).where(
            EvaluationRow.offer_id == offer_id, EvaluationRow.profile_id == profile_id
        )
        return self._session.scalar(statement)

    def add(self, offer: Offer) -> None:
        self._session.add(_to_offer_row(offer))
        # The tables have no relationship, so the offer must be written before its sources.
        self._session.flush()
        self._session.add_all(_to_source_row(offer.id, source) for source in offer.sources)
        self._session.flush()

    def save_evaluation(self, evaluation: Evaluation) -> None:
        result = {
            "passed": evaluation.passed,
            "excluded_rule": evaluation.excluded_rule,
            "notices": list(evaluation.notices),
        }
        statement = insert(EvaluationRow).values(
            offer_id=evaluation.offer_id, profile_id=evaluation.profile_id, **result
        )
        self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[EvaluationRow.offer_id, EvaluationRow.profile_id], set_=result
            )
        )

    def save_joined(self, offer: Offer) -> None:
        # Only the details: a mark of the person is never written over.
        self._session.execute(
            update(OfferRow).where(OfferRow.id == offer.id).values(**_details(offer))
        )
        statement = insert(OfferSourceRow).values(
            [_source_values(offer.id, source) for source in offer.sources]
        )
        # A saved link takes the new details and keeps its URLs. A link of another offer
        # stays as it is.
        self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[OfferSourceRow.source, OfferSourceRow.external_id],
                set_={name: statement.excluded[name] for name in _LINK_DETAIL_COLUMNS},
                where=OfferSourceRow.offer_id == offer.id,
            )
        )

    def load_new_offers(self, profile_id: UUID) -> list[Offer]:
        statement = (
            select(OfferRow)
            .join(EvaluationRow, EvaluationRow.offer_id == OfferRow.id)
            .where(EvaluationRow.profile_id == profile_id, OfferRow.status == "new")
            .order_by(OfferRow.added_at, OfferRow.id)
            .with_for_update(of=OfferRow)
        )
        return [
            _to_offer(row, self._session.scalars(_sources_of(row.id)).all())
            for row in self._session.scalars(statement).all()
        ]

    def lock_offers(self, offer_ids: Sequence[UUID]) -> list[Offer]:
        statement = (
            select(OfferRow)
            .where(OfferRow.id.in_(offer_ids))
            .order_by(OfferRow.added_at, OfferRow.id)
            .with_for_update(of=OfferRow)
        )
        return [
            _to_offer(row, self._session.scalars(_sources_of(row.id)).all())
            for row in self._session.scalars(statement).all()
        ]

    def set_status(self, offer_id: UUID, status: OfferStatus, *, at: datetime) -> None:
        self._session.execute(
            update(OfferRow)
            .where(OfferRow.id == offer_id)
            .values(status=status, status_changed_at=at)
        )

    def load_company_ads(self, company: str, profile_id: UUID) -> list[SavedAd]:
        # Locked, so that a mark made meanwhile waits for what is decided with them.
        statement = (
            select(OfferRow, EvaluationRow.passed)
            .outerjoin(
                EvaluationRow,
                and_(
                    EvaluationRow.offer_id == OfferRow.id,
                    EvaluationRow.profile_id == profile_id,
                ),
            )
            # `duplicate_key` is "title|company".
            .where(OfferRow.duplicate_key.endswith(f"|{company}", autoescape=True))
            .order_by(OfferRow.added_at, OfferRow.id)
            .with_for_update(of=OfferRow)
        )
        return [
            SavedAd(
                title=row.title,
                company=row.company,
                text=row.description,
                status=row.status,
                closes_on=row.closes_on,
                passed=passed,
            )
            for row, passed in self._session.execute(statement)
        ]


class PostgresOfferStore:
    """Implements `OfferStore`. `add` and `add_evaluation` are not part of it: tests use them."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, offer: Offer) -> None:
        """Save a new offer with its sources."""
        with transaction(self._engine) as session:
            session.add(_to_offer_row(offer))
            # The tables have no relationship, so the offer must be written before its sources.
            session.flush()
            session.add_all(_to_source_row(offer.id, source) for source in offer.sources)

    def add_evaluation(self, evaluation: Evaluation) -> None:
        with transaction(self._engine) as session:
            session.add(
                EvaluationRow(
                    offer_id=evaluation.offer_id,
                    profile_id=evaluation.profile_id,
                    passed=evaluation.passed,
                    excluded_rule=evaluation.excluded_rule,
                    notices=list(evaluation.notices),
                )
            )

    @contextmanager
    def open_batch(self) -> Iterator[PostgresOfferBatchWriter]:
        with transaction(self._engine) as session:
            _lock_many_offers(session)
            yield PostgresOfferBatchWriter(session)

    def list_for_profile(self, profile_id: UUID, *, today: date) -> list[OfferSummary]:
        """Every offer that is not new, and the new ones that passed this profile.

        A new offer whose closing date is before `today` is left out. The newest saved
        comes first.
        """
        statement = (
            select(OfferRow, EvaluationRow.notices)
            .outerjoin(
                EvaluationRow,
                and_(
                    EvaluationRow.offer_id == OfferRow.id,
                    EvaluationRow.profile_id == profile_id,
                ),
            )
            .where(
                or_(
                    OfferRow.status != "new",
                    and_(
                        EvaluationRow.passed.is_(True),
                        or_(OfferRow.closes_on.is_(None), OfferRow.closes_on >= today),
                    ),
                )
            )
            .order_by(OfferRow.added_at.desc(), OfferRow.id)
        )
        with transaction(self._engine) as session:
            return [
                _to_summary(row, notices, today=today)
                for row, notices in session.execute(statement)
            ]

    def load(self, offer_id: UUID) -> Offer | None:
        with transaction(self._engine) as session:
            row = session.get(OfferRow, offer_id)
            if row is None:
                return None
            return _to_offer(row, session.scalars(_sources_of(offer_id)).all())

    def load_many(self, offer_ids: Sequence[UUID]) -> list[Offer]:
        statement = (
            select(OfferSourceRow)
            .where(OfferSourceRow.offer_id.in_(offer_ids))
            .order_by(OfferSourceRow.source, OfferSourceRow.external_id)
        )
        with transaction(self._engine) as session:
            sources: dict[UUID, list[OfferSourceRow]] = {}
            for source in session.scalars(statement):
                sources.setdefault(source.offer_id, []).append(source)
            rows = session.scalars(select(OfferRow).where(OfferRow.id.in_(offer_ids)))
            return [_to_offer(row, sources.get(row.id, [])) for row in rows]

    def mark(self, offer_id: UUID, status: OfferStatus, *, at: datetime) -> bool:
        """Set the status, and say if there is such an offer.

        The status date changes only when the status does.
        """
        with transaction(self._engine) as session:
            # Locked, so that of two marks at once the second one sees the first.
            row = session.get(OfferRow, offer_id, with_for_update=True)
            if row is None:
                return False
            if row.status != status:
                row.status = status
                row.status_changed_at = at
            return True

    def load_texts(self, offer_ids: Sequence[UUID]) -> dict[UUID, str | None]:
        statement = select(OfferRow.id, OfferRow.description).where(OfferRow.id.in_(offer_ids))
        with transaction(self._engine) as session:
            return {offer_id: text for offer_id, text in session.execute(statement)}

    def mark_many(
        self,
        offer_ids: Sequence[UUID],
        status: OfferStatus,
        *,
        from_status: OfferStatus,
        at: datetime,
    ) -> list[UUID]:
        # One statement: Postgres checks the status again after waiting for a locked row.
        statement = (
            update(OfferRow)
            .where(OfferRow.id.in_(offer_ids), OfferRow.status == from_status)
            .values(status=status, status_changed_at=at)
            .returning(OfferRow.id)
        )
        with transaction(self._engine) as session:
            _lock_many_offers(session)
            return list(session.scalars(statement))


def _sources_of(offer_id: UUID) -> Select[tuple[OfferSourceRow]]:
    return (
        select(OfferSourceRow)
        .where(OfferSourceRow.offer_id == offer_id)
        .order_by(OfferSourceRow.source, OfferSourceRow.external_id)
    )


def _to_offer_row(offer: Offer) -> OfferRow:
    return OfferRow(
        id=offer.id,
        added_at=offer.added_at,
        status=offer.status,
        status_changed_at=offer.status_changed_at,
        **_details(offer),
    )


def _details(offer: Offer) -> dict[str, Any]:
    """The columns that come from the sources, without the status and the dates of the app."""
    return {
        "title": offer.title,
        "company": offer.company,
        "description": offer.description,
        "worldwide": offer.worldwide,
        "regions": list(offer.regions),
        "countries": list(offer.countries),
        "workplace": offer.workplace,
        "seniority": offer.seniority,
        "contract_type": offer.contract_type,
        "salary_min": offer.salary_min,
        "salary_max": offer.salary_max,
        "salary_currency": offer.salary_currency,
        "salary_period": offer.salary_period,
        "posted_on": offer.posted_on,
        "closes_on": offer.closes_on,
        "duplicate_key": comparison_key(offer.title, offer.company),
    }


def _to_source_row(offer_id: UUID, source: OfferSource) -> OfferSourceRow:
    return OfferSourceRow(**_source_values(offer_id, source))


def _source_values(offer_id: UUID, source: OfferSource) -> dict[str, Any]:
    details = source.details
    return {
        "offer_id": offer_id,
        "source": source.source,
        "external_id": source.external_id,
        "page_url": source.page_url,
        "apply_url": source.apply_url,
        "worldwide": details.worldwide if details is not None else None,
        "regions": list(details.regions) if details is not None else None,
        "countries": list(details.countries) if details is not None else None,
        "description": details.description if details is not None else None,
        "closes_on": details.closes_on if details is not None else None,
    }


def _to_source(row: OfferSourceRow) -> OfferSource:
    details = None
    if row.worldwide is not None:
        details = CopyDetails(
            worldwide=row.worldwide,
            regions=tuple(row.regions),
            countries=tuple(row.countries),
            description=row.description,
            closes_on=row.closes_on,
        )
    return OfferSource(row.source, row.external_id, row.page_url, row.apply_url, details)


def _to_summary(row: OfferRow, notices: list[str] | None, *, today: date) -> OfferSummary:
    return OfferSummary(
        id=row.id,
        title=row.title,
        company=row.company,
        worldwide=row.worldwide,
        regions=tuple(row.regions),
        countries=tuple(row.countries),
        workplace=row.workplace,
        status=row.status,
        posted_on=row.posted_on,
        # Postgres answers in the time zone of the connection.
        added_at=row.added_at.astimezone(UTC),
        status_changed_at=row.status_changed_at.astimezone(UTC),
        notices=tuple(notices or ()),
        closed=is_closed(row.closes_on, today=today),
        open_countries=tuple(sorted(covered_countries(row.regions, row.countries))),
    )


def _to_offer(row: OfferRow, sources: Sequence[OfferSourceRow]) -> Offer:
    return Offer(
        id=row.id,
        title=row.title,
        company=row.company,
        worldwide=row.worldwide,
        regions=tuple(row.regions),
        countries=tuple(row.countries),
        workplace=row.workplace,
        description=row.description,
        salary_min=row.salary_min,
        salary_max=row.salary_max,
        salary_currency=row.salary_currency,
        salary_period=row.salary_period,
        seniority=row.seniority,
        contract_type=row.contract_type,
        posted_on=row.posted_on,
        closes_on=row.closes_on,
        added_at=row.added_at.astimezone(UTC),
        status=row.status,
        status_changed_at=row.status_changed_at.astimezone(UTC),
        sources=tuple(_to_source(source) for source in sources),
    )
