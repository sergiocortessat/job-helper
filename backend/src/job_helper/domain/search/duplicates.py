"""Finds the offers that are the same one, and joins their details."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields, replace
from datetime import date, datetime
from uuid import UUID

from job_helper.domain.offers.offer import FoundOffer, Offer, OfferSource
from job_helper.domain.offers.title_match import WORD
from job_helper.shared.text import normalize

# Endings of a title that only say the job is open to any gender.
_GENDER_MARKS = (
    re.compile(r"\([mfwdx](?:/[mfwdx])+\)"),  # "(m/f/d)", "(f/m/x)", "(m/w/d)"
    re.compile(r"\(all genders\)"),
    re.compile(r"(?<=\w\w)/a(?!\w)"),  # "desarrollador/a"
)


@dataclass(frozen=True)
class JoinedOffer:
    """One offer made from all its copies, with every place it was found."""

    offer: FoundOffer
    sources: tuple[OfferSource, ...]


def duplicate_key(title: str, company: str | None) -> tuple[str, str] | None:
    """The title and the company, written the same way for all the copies of an offer.

    Without a company, or when one of them has no words, there is no key.
    """
    if company is None:
        return None
    title = normalize(title)
    for mark in _GENDER_MARKS:
        title = mark.sub("", title)
    title_words = " ".join(WORD.findall(title))
    company_words = " ".join(WORD.findall(normalize(company)))
    if not title_words or not company_words:
        return None
    return title_words, company_words


def comparison_key(title: str, company: str | None) -> str | None:
    """`duplicate_key` as one text, to save it with the offer and search by it.

    The words never hold "|". A change to `duplicate_key` needs a migration that writes
    the saved keys again.
    """
    key = duplicate_key(title, company)
    return "|".join(key) if key is not None else None


def join_duplicates(offers: Sequence[FoundOffer]) -> list[JoinedOffer]:
    """Join the copies of each offer, in the order in which each offer first appears."""
    groups: list[list[FoundOffer]] = []
    # The first group that has each source id or each title and company.
    group_by_mark: dict[tuple[str, ...], int] = {}
    for offer in offers:
        marks: list[tuple[str, ...]] = [("id", offer.source.source, offer.source.external_id)]
        key = duplicate_key(offer.title, offer.company)
        if key is not None:
            marks.append(("title", *key))

        known_groups = [group_by_mark[mark] for mark in marks if mark in group_by_mark]
        if known_groups:
            index = min(known_groups)
        else:
            index = len(groups)
            groups.append([])

        groups[index].append(offer)
        for mark in marks:
            group_by_mark[mark] = min(index, group_by_mark.get(mark, index))
    return [_join_copies(copies) for copies in groups]


def is_same_offer(saved: Offer, found: JoinedOffer) -> bool:
    """Say whether a saved offer and a found one are the same offer."""
    saved_ids = {(source.source, source.external_id) for source in saved.sources}
    if any((source.source, source.external_id) in saved_ids for source in found.sources):
        return True
    key = duplicate_key(saved.title, saved.company)
    return key is not None and key == duplicate_key(found.offer.title, found.offer.company)


def new_offer(found: JoinedOffer, *, offer_id: UUID, added_at: datetime) -> Offer:
    """The offer to save for one that was not saved yet."""
    details = {
        field.name: getattr(found.offer, field.name)
        for field in fields(FoundOffer)
        if field.name != "source"
    }
    return Offer(
        id=offer_id,
        added_at=added_at,
        status="new",
        status_changed_at=added_at,
        sources=found.sources,
        **details,
    )


def join_saved_offer(saved: Offer, found: JoinedOffer) -> Offer:
    """Add what was found to a saved offer. Its id, status and dates of the app do not change."""
    joined = _join_details(saved, found.offer)
    return replace(joined, sources=_unique_sources((*saved.sources, *found.sources)))


def _join_copies(copies: list[FoundOffer]) -> JoinedOffer:
    offer = copies[0]
    for other in copies[1:]:
        offer = _join_details(offer, other)
    return JoinedOffer(offer, _unique_sources(copy.source for copy in copies))


def _join_details[T: (FoundOffer, Offer)](first: T, second: FoundOffer) -> T:
    """`first` with the details of `second` that it does not have."""
    worldwide = first.worldwide or second.worldwide
    # The amounts, the currency and the period always come from the same copy.
    salary = second if _has_salary(second) and not _has_salary(first) else first
    return replace(
        first,
        company=first.company if first.company is not None else second.company,
        worldwide=worldwide,
        regions=() if worldwide else tuple(sorted({*first.regions, *second.regions})),
        countries=() if worldwide else tuple(sorted({*first.countries, *second.countries})),
        workplace=first.workplace if first.workplace is not None else second.workplace,
        description=first.description if first.description is not None else second.description,
        salary_min=salary.salary_min,
        salary_max=salary.salary_max,
        salary_currency=salary.salary_currency,
        salary_period=salary.salary_period,
        seniority=first.seniority if first.seniority is not None else second.seniority,
        contract_type=(
            first.contract_type if first.contract_type is not None else second.contract_type
        ),
        posted_on=_later_date(first.posted_on, second.posted_on),
        closes_on=_later_date(first.closes_on, second.closes_on),
    )


def _has_salary(offer: FoundOffer | Offer) -> bool:
    return offer.salary_min is not None or offer.salary_max is not None


def _later_date(first: date | None, second: date | None) -> date | None:
    return max((day for day in (first, second) if day is not None), default=None)


def _unique_sources(sources: Iterable[OfferSource]) -> tuple[OfferSource, ...]:
    """Each source and external id once. The first one wins."""
    unique: dict[tuple[str, str], OfferSource] = {}
    for source in sources:
        unique.setdefault((source.source, source.external_id), source)
    return tuple(unique.values())
