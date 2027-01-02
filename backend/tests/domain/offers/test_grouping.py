"""The groups of new ads of one job (RF-17 to RF-20 and CB-09). Fictional offers only."""

import random
from datetime import UTC, datetime, timedelta
from uuid import UUID

from job_helper.domain.offers.grouping import Ad, group_ads, group_key
from job_helper.domain.profiles.search_profile import SearchAreas

WORLD = SearchAreas(worldwide=True, regions=(), countries=())
EUROPE = SearchAreas(worldwide=False, regions=("europe",), countries=())
BASE = " ".join(f"skill{number}" for number in range(100))
START = datetime(2027, 1, 1, 9, tzinfo=UTC)
COMPANY = "Example Labs"
CITIES = [
    ("Warsaw", "Poland"),
    ("Madrid", "Spain"),
    ("Berlin", "Germany"),
    ("Lisbon", "Portugal"),
    ("Paris", "France"),
]


def _text_with_changes(count: int) -> str:
    words = BASE.split()
    for index in range(count):
        words[index] = f"other{count}x{index}"
    return " ".join(words)


def _ad(
    number: int,
    title: str,
    *,
    text: str | None = BASE,
    company: str | None = COMPANY,
    countries: tuple[str, ...] = (),
    worldwide: bool = False,
    regions: tuple[str, ...] = (),
) -> Ad:
    return Ad(
        id=UUID(int=number + 1),
        title=title,
        company=company,
        added_at=START + timedelta(minutes=number),
        worldwide=worldwide,
        regions=regions,
        countries=countries,
        notices=(),
        text=text,
    )


def _city_ads(count: int) -> list[Ad]:
    ads = []
    for number in range(count):
        city, country = CITIES[number % len(CITIES)]
        ads.append(
            _ad(
                number,
                f"Software Engineer, AI Data - {city}, {country}",
                text=_text_with_changes(number % 3),
                countries=(country[:2].upper(),),
            )
        )
    return ads


def test_53_ads_with_small_differences_are_one_group() -> None:
    # Scenario 9: one job published for 53 places.
    ads = []
    for number in range(53):
        city = f"Town{number:02d}"
        ads.append(
            _ad(
                number,
                f"Software Engineer, AI Data - {city}, Poland",
                text=_text_with_changes(number % 4),
                countries=("PL",),
            )
        )

    groups = group_ads(ads, work_country="PL", areas=EUROPE)

    assert len(groups) == 1
    assert len(groups[0].ads) == 53
    assert groups[0].title == "Software Engineer, AI Data"


def test_payments_and_warsaw_with_different_texts_stay_apart() -> None:
    # Scenario 16: two pairs with the same shape of title and different texts between them.
    ads = [
        _ad(1, "Engineer - Payments, Poland", text=BASE, countries=("PL",)),
        _ad(2, "Engineer - Payments, Poland", text=BASE, countries=("PL",)),
        _ad(3, "Engineer - Warsaw, Poland", text=_text_with_changes(0), countries=("PL",)),
        _ad(4, "Engineer - Warsaw, Poland", text=_text_with_changes(0), countries=("PL",)),
    ]
    ads[2] = _ad(3, "Engineer - Warsaw, Poland", text="Totally different words " * 30)
    ads[3] = _ad(4, "Engineer - Warsaw, Poland", text="Totally different words " * 30)

    groups = group_ads(ads, work_country="PL", areas=EUROPE)

    assert sorted(sorted(ad.id.int for ad in group.ads) for group in groups) == [[2, 3], [4, 5]]
    assert len(groups) == 2
    assert {group.ads[0].place for group in groups} == {"Payments, Poland", "Warsaw, Poland"}


def test_sixteen_titles_that_differ_by_topic_stay_apart() -> None:
    # The title without its place differs by topic, so the ads are different jobs.
    topics = [f"Topic{number:02d}" for number in range(16)]
    ads = []
    for number, topic in enumerate(topics):
        for copy in range(2):
            title = f"{topic} Engineer - Warsaw, Poland"
            ads.append(_ad(number * 2 + copy, title, countries=("PL",)))

    groups = group_ads(ads, work_country="PL", areas=EUROPE)

    # Each topic is its own group of its two copies; no two topics share one.
    assert len(groups) == 16
    assert {group.title for group in groups} == {f"{topic} Engineer" for topic in topics}
    assert all(len(group.ads) == 2 for group in groups)


def test_ads_without_text_company_or_place_are_never_grouped() -> None:
    ads = [
        _ad(1, "Engineer - Warsaw, Poland", text=None, countries=("PL",)),
        _ad(2, "Engineer - Warsaw, Poland", text=None, countries=("PL",)),
        _ad(3, "Engineer - Warsaw, Poland", text="   ", countries=("PL",)),
        _ad(4, "Engineer - Warsaw, Poland", text="   ", countries=("PL",)),
        _ad(5, "Engineer - Warsaw, Poland", company=None, countries=("PL",)),
        _ad(6, "Engineer - Warsaw, Poland", company=None, countries=("PL",)),
        _ad(7, "Engineer", countries=("PL",)),
        _ad(8, "Engineer", countries=("PL",)),
    ]

    assert group_ads(ads, work_country="PL", areas=EUROPE) == []
    assert group_key("Engineer - Warsaw, Poland", None) is None


def test_just_under_and_just_over_the_limit_in_a_group() -> None:
    # Scenario 18: 0.94 stays apart, 0.95 joins.
    under = [
        _ad(1, "Engineer - Warsaw, Poland", text=BASE, countries=("PL",)),
        _ad(2, "Engineer - Madrid, Spain", text=_text_with_changes(6), countries=("ES",)),
    ]
    over = [
        _ad(1, "Engineer - Warsaw, Poland", text=BASE, countries=("PL",)),
        _ad(2, "Engineer - Madrid, Spain", text=_text_with_changes(5), countries=("ES",)),
    ]

    assert group_ads(under, work_country="PL", areas=EUROPE) == []
    assert len(group_ads(over, work_country="PL", areas=EUROPE)) == 1


def test_the_same_groups_in_any_order() -> None:
    # Scenario 18: the groups are the same whatever order they are read in.
    ads = _city_ads(12) + [
        _ad(40, "Engineer - Payments, Poland", countries=("PL",)),
        _ad(41, "Engineer - Payments, Poland", countries=("PL",)),
    ]

    def signature(groups):
        return sorted(
            (group.title, tuple(sorted(ad.id.int for ad in group.ads))) for group in groups
        )

    expected = signature(group_ads(ads, work_country="PL", areas=EUROPE))
    for seed in range(5):
        shuffled = list(ads)
        random.Random(seed).shuffle(shuffled)
        assert signature(group_ads(shuffled, work_country="PL", areas=EUROPE)) == expected


def test_the_first_ad_is_the_one_for_the_work_country() -> None:
    ads = [
        _ad(1, "Engineer - Berlin, Germany", countries=("DE",)),
        _ad(2, "Engineer - Warsaw, Poland", countries=("PL",)),
        _ad(3, "Engineer - Madrid, Spain", countries=("ES",)),
    ]

    [group] = group_ads(ads, work_country="PL", areas=WORLD)

    # The two others fit no country of the profile: they are ordered by their place text.
    assert [ad.place for ad in group.ads] == ["Warsaw, Poland", "Berlin, Germany", "Madrid, Spain"]
    assert group.notices == ()


def test_chosen_countries_order_the_first_ad_without_a_work_country() -> None:
    chosen = SearchAreas(worldwide=False, regions=(), countries=("ES", "DE"))
    ads = [
        _ad(1, "Engineer - Warsaw, Poland", countries=("PL",)),
        _ad(2, "Engineer - Berlin, Germany", countries=("DE",)),
        _ad(3, "Engineer - Madrid, Spain", countries=("ES",)),
    ]

    [group] = group_ads(ads, work_country=None, areas=chosen)

    assert [ad.place for ad in group.ads][:2] == ["Madrid, Spain", "Berlin, Germany"]


def test_the_first_ad_by_region_when_no_country_is_chosen() -> None:
    ads = [
        _ad(1, "Engineer - Bogota, Colombia", countries=("CO",)),
        _ad(2, "Engineer - Lisbon, Portugal", countries=("PT",)),
        _ad(3, "Engineer - Paris, France", countries=("FR",)),
    ]

    [group] = group_ads(ads, work_country=None, areas=EUROPE)

    assert [ad.place for ad in group.ads][0] in {"Lisbon, Portugal", "Paris, France"}
    assert group.ads[-1].place == "Bogota, Colombia"


def test_a_group_where_no_ad_fits_has_the_location_notice() -> None:
    # Scenario 11: no ad for the countries of the profile.
    ads = [
        _ad(1, "Engineer - Berlin, Germany", countries=("DE",)),
        _ad(2, "Engineer - Lisbon, Portugal", countries=("PT",)),
    ]

    [group] = group_ads(ads, work_country="PL", areas=EUROPE)

    assert group.notices == ("location_check_hiring",)


def test_a_group_with_a_worldwide_ad_has_no_notice() -> None:
    ads = [
        _ad(1, "Engineer - Berlin, Germany", countries=("DE",)),
        _ad(2, "Engineer - Lisbon, Portugal", worldwide=True),
    ]

    [group] = group_ads(ads, work_country="PL", areas=EUROPE)

    assert "location_check_hiring" not in group.notices
