"""Tables of the offers, their sources and their evaluations, and their repository."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
    Numeric,
    Text,
    and_,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from job_helper.application.offers.offer_content import OfferSummary
from job_helper.domain.offers.offer import (
    OFFER_STATUSES,
    SALARY_PERIODS,
    Evaluation,
    Offer,
    OfferSource,
    OfferStatus,
)
from job_helper.domain.profiles.rules import REGIONS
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


class OfferSourceRow(Base):
    """One place an offer was found. A source has each of its ids only once."""

    __tablename__ = "offer_sources"
    __table_args__ = (
        CheckConstraint(r"source ~ '\S'", name="source_not_blank"),
        CheckConstraint(r"external_id ~ '\S'", name="external_id_not_blank"),
        CheckConstraint("page_url ~* '^https?://'", name="page_url_is_web_link"),
        CheckConstraint("apply_url ~* '^https?://'", name="apply_url_is_web_link"),
    )

    source: Mapped[str] = mapped_column(Text, primary_key=True)
    external_id: Mapped[str] = mapped_column(Text, primary_key=True)
    offer_id: Mapped[UUID] = mapped_column(ForeignKey(OfferRow.id, ondelete="CASCADE"), index=True)
    page_url: Mapped[str] = mapped_column(Text)
    apply_url: Mapped[str | None] = mapped_column(Text)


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


class PostgresOfferStore:
    """Implements `OfferStore`. `add` and `add_evaluation` are not part of it yet."""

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

    def list_for_profile(self, profile_id: UUID) -> list[OfferSummary]:
        """Every offer that is not new, and the new ones that passed this profile.

        The newest saved comes first.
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
            .where(or_(OfferRow.status != "new", EvaluationRow.passed.is_(True)))
            .order_by(OfferRow.added_at.desc(), OfferRow.id)
        )
        with transaction(self._engine) as session:
            return [_to_summary(row, notices) for row, notices in session.execute(statement)]

    def load(self, offer_id: UUID) -> Offer | None:
        sources = (
            select(OfferSourceRow)
            .where(OfferSourceRow.offer_id == offer_id)
            .order_by(OfferSourceRow.source, OfferSourceRow.external_id)
        )
        with transaction(self._engine) as session:
            row = session.get(OfferRow, offer_id)
            if row is None:
                return None
            return _to_offer(row, session.scalars(sources).all())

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


def _to_offer_row(offer: Offer) -> OfferRow:
    return OfferRow(
        id=offer.id,
        title=offer.title,
        company=offer.company,
        description=offer.description,
        worldwide=offer.worldwide,
        regions=list(offer.regions),
        countries=list(offer.countries),
        workplace=offer.workplace,
        seniority=offer.seniority,
        contract_type=offer.contract_type,
        salary_min=offer.salary_min,
        salary_max=offer.salary_max,
        salary_currency=offer.salary_currency,
        salary_period=offer.salary_period,
        posted_on=offer.posted_on,
        closes_on=offer.closes_on,
        added_at=offer.added_at,
        status=offer.status,
        status_changed_at=offer.status_changed_at,
    )


def _to_source_row(offer_id: UUID, source: OfferSource) -> OfferSourceRow:
    return OfferSourceRow(
        offer_id=offer_id,
        source=source.source,
        external_id=source.external_id,
        page_url=source.page_url,
        apply_url=source.apply_url,
    )


def _to_summary(row: OfferRow, notices: list[str] | None) -> OfferSummary:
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
        sources=tuple(
            OfferSource(item.source, item.external_id, item.page_url, item.apply_url)
            for item in sources
        ),
    )
