"""Puts together the ads of one job that a company publishes once for each city.

Nothing is joined or saved differently. In doubt, ads stay apart.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from job_helper.domain.offers.offer import Offer, OfferStatus
from job_helper.domain.offers.text_similarity import (
    MIN_TEXT_SIMILARITY,
    count_words,
    word_similarity,
)
from job_helper.domain.offers.title_place import split_place
from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.search.duplicates import duplicate_key
from job_helper.domain.search.fit import fit_rank
from job_helper.domain.search.tally import is_listed
from job_helper.shared.text import normalize

# The title without its place, and the company, as all the ads of a job write them.
GroupKey = tuple[str, str]


@dataclass(frozen=True)
class Ad:
    """A listed new offer that can be in a group."""

    id: UUID
    title: str
    company: str | None
    added_at: datetime
    worldwide: bool
    regions: tuple[str, ...]
    countries: tuple[str, ...]
    notices: tuple[str, ...]
    text: str | None


@dataclass(frozen=True)
class SavedAd:
    """A saved offer of a company, to compare a new one with."""

    title: str
    company: str | None
    text: str | None
    status: OfferStatus
    closes_on: date | None
    # What the evaluation of the profile that searches says, or `None` without one.
    passed: bool | None


@dataclass(frozen=True)
class PlacedAd:
    id: UUID
    # As it is written in the title.
    place: str


@dataclass(frozen=True)
class AdGroup:
    """Two ads or more of one job, the best one for the profile first."""

    # The title of the first ad without its place.
    title: str
    ads: tuple[PlacedAd, ...]
    notices: tuple[str, ...]


def group_key(title: str, company: str | None) -> GroupKey | None:
    """What the ads of one job share. `None` without a company or a place in the title."""
    split = split_place(title)
    if split is None:
        return None
    return duplicate_key(split[0], company)


def group_ads(ads: Sequence[Ad], *, work_country: str | None, areas: SearchAreas) -> list[AdGroup]:
    """The groups of two ads or more.

    From the oldest to the newest, each ad joins the first group of its key whose first ad
    has practically the same text, or starts another one.
    """
    groups_by_key: dict[GroupKey, list[list[tuple[Ad, Counter[str]]]]] = {}
    for ad in sorted(ads, key=lambda ad: (ad.added_at, ad.id)):
        key = group_key(ad.title, ad.company)
        words = count_words(ad.text)
        if key is None or not words:
            continue
        groups = groups_by_key.setdefault(key, [])
        for group in groups:
            if word_similarity(group[0][1], words) >= MIN_TEXT_SIMILARITY:
                group.append((ad, words))
                break
        else:
            groups.append([(ad, words)])

    return [
        _build_group([ad for ad, _ in group], work_country, areas)
        for groups in groups_by_key.values()
        for group in groups
        if len(group) > 1
    ]


def _build_group(ads: list[Ad], work_country: str | None, areas: SearchAreas) -> AdGroup:
    def fit(ad: Ad) -> int:
        return fit_rank(ad.worldwide, ad.regions, ad.countries, work_country, areas)

    def order(ad: Ad) -> tuple[int, str, UUID]:
        return fit(ad), normalize(split_place(ad.title)[1]), ad.id

    ordered = sorted(ads, key=order)
    first = ordered[0]

    # The rank of an ad without any place: no ad fits when none does better.
    no_fit = fit_rank(False, (), (), work_country, areas)
    # Without a country of work, the whole world leaves no ad out.
    any_place_fits = work_country is None and areas.worldwide
    notices = first.notices
    if not any_place_fits and all(fit(ad) >= no_fit for ad in ordered):
        notices = tuple(dict.fromkeys((*notices, "location_check_hiring")))

    return AdGroup(
        title=split_place(first.title)[0],
        ads=tuple(PlacedAd(ad.id, split_place(ad.title)[1]) for ad in ordered),
        notices=notices,
    )


def arrives_dismissed(offer: Offer, saved_ads: Sequence[SavedAd], *, today: date) -> bool:
    """Say whether a new offer is saved as `dismissed`.

    It is when the saved ads of its job that count are two or more and all `dismissed`. An
    ad counts when the person marked it or the list of the profile shows it.
    """
    key = group_key(offer.title, offer.company)
    words = count_words(offer.description)
    if key is None or not words:
        return False
    # `is_listed` reads only the status and the closing date, which a `SavedAd` has too.
    counted = [
        ad
        for ad in saved_ads
        if group_key(ad.title, ad.company) == key and is_listed(ad, ad.passed, today=today)
    ]
    # Without two dismissed ads there is no need to read the texts.
    if sum(ad.status == "dismissed" for ad in counted) < 2:
        return False
    statuses = [
        ad.status
        for ad in counted
        if word_similarity(count_words(ad.text), words) >= MIN_TEXT_SIMILARITY
    ]
    return len(statuses) > 1 and all(status == "dismissed" for status in statuses)
