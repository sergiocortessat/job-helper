"""Use case: list the offers of a search profile."""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime
from uuid import UUID

from job_helper.application.offers.offer_content import (
    GroupAd,
    OfferCounts,
    OfferGroup,
    OfferSummary,
    ProfileOffers,
)
from job_helper.application.ports import OfferStore, SearchProfileStore
from job_helper.domain.offers.grouping import Ad, AdGroup, group_ads, group_key
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.shared.errors import SearchProfileNotFoundError


def list_profile_offers(
    profiles: SearchProfileStore,
    offers: OfferStore,
    *,
    profile_id: UUID,
    now: Callable[[], datetime],
) -> ProfileOffers:
    """Return the listed offers and how many are in each status.

    The new ads of one job are one row, counted once, where its newest ad would be.
    Raise `SearchProfileNotFoundError` if there is no such profile.
    """
    profile = profiles.load(profile_id)
    if profile is None:
        raise SearchProfileNotFoundError()
    # `now` is in UTC, so a closing date is compared with the day in UTC.
    listed = offers.list_for_profile(profile_id, today=now().date())
    rows = _group_rows(offers, profile, listed)
    counts = OfferCounts(**Counter(row.status for row in rows))
    return ProfileOffers(counts=counts, offers=tuple(rows))


def _group_rows(
    offers: OfferStore, profile: SearchProfile, listed: list[OfferSummary]
) -> list[OfferSummary]:
    """The rows of the list, in the same order, with each group as one row."""
    # Only the texts of the new offers that share a key with another one are read.
    keys = {
        offer.id: key
        for offer in listed
        if offer.status == "new" and (key := group_key(offer.title, offer.company)) is not None
    }
    ads_per_key = Counter(keys.values())
    candidates = [offer for offer in listed if offer.id in keys and ads_per_key[keys[offer.id]] > 1]
    if not candidates:
        return listed

    texts = offers.load_texts([offer.id for offer in candidates])
    groups = group_ads(
        [_to_ad(offer, texts.get(offer.id)) for offer in candidates],
        work_country=profile.work_country,
        areas=profile.search_areas,
    )
    group_by_id = {ad.id: group for group in groups for ad in group.ads}
    offers_by_id = {offer.id: offer for offer in candidates}

    rows: list[OfferSummary] = []
    shown: set[UUID] = set()
    for offer in listed:
        group = group_by_id.get(offer.id)
        if group is None:
            rows.append(offer)
        # A group is shown at its newest ad, which comes first in the list.
        elif offer.id not in shown:
            shown.update(ad.id for ad in group.ads)
            rows.append(_to_row(group, offers_by_id))
    return rows


def _to_ad(offer: OfferSummary, text: str | None) -> Ad:
    return Ad(
        id=offer.id,
        title=offer.title,
        company=offer.company,
        added_at=offer.added_at,
        worldwide=offer.worldwide,
        regions=offer.regions,
        countries=offer.countries,
        notices=offer.notices,
        text=text,
    )


def _to_row(group: AdGroup, offers_by_id: dict[UUID, OfferSummary]) -> OfferSummary:
    """The first ad of the group, with the group."""
    ads = []
    for placed in group.ads:
        fields = asdict(offers_by_id[placed.id])
        del fields["group"]
        ads.append(GroupAd(**fields, place=placed.place))
    content = OfferGroup(
        title=group.title,
        place=group.ads[0].place,
        ad_count=len(ads),
        more_ads=len(ads) - 1,
        notices=group.notices,
        ads=tuple(ads),
    )
    return replace(offers_by_id[group.ads[0].id], group=content)
