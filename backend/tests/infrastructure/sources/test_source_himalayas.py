"""The Himalayas reader: queries, paging, fields and batches (RF-03, RF-04, RF-08 to RF-11)."""

from typing import Any

import httpx
import pytest
from source_fakes import (
    EUROPE,
    NOW,
    NOW_UNIX,
    ONE_MONTH_UNIX,
    WORLDWIDE,
    FakeClock,
    FakeSource,
    Route,
    assert_same_shape,
    himalayas_job,
    himalayas_page,
    json_response,
    params_of,
)

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES
from job_helper.infrastructure.sources.himalayas import HimalayasFetcher
from job_helper.shared.errors import OfferSourceUnavailableError

NO_PLACES = SearchAreas(worldwide=False, regions=(), countries=())
SERVER_TERM = JobTitle(title="Backend Developer", synonyms=("Server Developer",))
ONE_TERM = (JobTitle(title="Backend Developer", synonyms=()),)
ALLOWED_PARAMS = {"q", "worldwide", "page", "country", "exclude_worldwide"}


def _fetcher(source: FakeSource, clock: FakeClock) -> HimalayasFetcher:
    return HimalayasFetcher(
        transport=httpx.MockTransport(source),
        clock=clock.now,
        sleep=clock.sleep,
        now=lambda: NOW,
    )


def _read(
    source: FakeSource,
    clock: FakeClock,
    titles: tuple[JobTitle, ...] = (SERVER_TERM,),
    areas: SearchAreas = EUROPE,
) -> list[OfferBatch]:
    return list(_fetcher(source, clock).fetch(titles, areas))


def _empty(request: httpx.Request) -> httpx.Response:
    return json_response(himalayas_page([]))


def _one_page(jobs: list[Any], total: Any = None) -> Route:
    """Answers the first page with `jobs` and every later page, and every country, with none."""

    def route(request: httpx.Request) -> httpx.Response:
        params = params_of(request)
        if params.get("page") == "1" and "country" not in params:
            return json_response(himalayas_page(jobs, total))
        return _empty(request)

    return route


def _worldwide_queries(source: FakeSource) -> list[dict[str, str]]:
    return [params_of(r) for r in source.requests if "worldwide" in params_of(r)]


def test_europe_is_asked_country_by_country() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock)

    queries = [params_of(request) for request in source.requests]
    for term in ("Backend Developer", "Server Developer"):
        asked = {q["country"] for q in queries if q.get("q") == term and "country" in q}
        assert asked == REGION_COUNTRIES["europe"]
        assert {"GB", "CH", "NO", "UA", "CY"} <= asked
        assert sum(1 for q in queries if q.get("q") == term and "worldwide" in q) == 1
    assert len(queries) == 2 * (1 + len(REGION_COUNTRIES["europe"]))


def test_country_queries_exclude_the_worldwide_offers() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, areas=SearchAreas(False, (), ("ES",)))

    country_queries = [params_of(r) for r in source.requests if "country" in params_of(r)]
    assert country_queries == [
        {"q": "Backend Developer", "country": "ES", "exclude_worldwide": "true", "page": "1"},
        {"q": "Server Developer", "country": "ES", "exclude_worldwide": "true", "page": "1"},
    ]


def test_whole_world_is_asked_with_and_without_a_place() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, areas=WORLDWIDE)

    queries = [params_of(request) for request in source.requests]
    assert len(queries) == 4
    assert all("country" not in q for q in queries)
    for term in ("Backend Developer", "Server Developer"):
        kinds = sorted(q.get("worldwide", "") for q in queries if q["q"] == term)
        assert kinds == ["", "true"]


def test_unknown_country_is_reported_and_reading_goes_on() -> None:
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        params = params_of(request)
        if params.get("country") == "CY":
            return json_response({"error": "unknown"}, status=400)
        if params.get("country") == "ES":
            return json_response(himalayas_page([himalayas_job(1)]))
        return _empty(request)

    source = FakeSource(route, clock)
    batches = _read(source, clock, areas=SearchAreas(False, (), ("CY", "ES")))

    assert [place for batch in batches for place in batch.unknown_places] == ["CY"]
    # Both terms find the same Spanish offer, which is given once.
    assert sum(len(batch.offers) for batch in batches) == 1


@pytest.mark.parametrize(
    ("count", "title", "total", "asked"),
    [
        (0, "Backend Developer", 100, 1),
        (5, "Backend Developer", 5, 1),
        (5, "Backend Developer", 100, 2),
        (5, "Backend Developer", None, 2),
        (5, "Backend Developer", "5", 2),
        (5, "Backend Developer", True, 2),
        (20, "Backend Developer", 20, 2),
        (20, "Backend Developer", None, 2),
        (5, "Sales Manager", 100, 1),
        (20, "Sales Manager", None, 1),
    ],
)
def test_next_page_only_after_a_matching_page(
    count: int, title: str, total: Any, asked: int
) -> None:
    clock = FakeClock()
    jobs = [himalayas_job(number, title=title) for number in range(count)]
    source = FakeSource(_one_page(jobs, total), clock)
    _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    assert len(_worldwide_queries(source)) == asked


def test_paging_stops_at_ten_pages_and_says_more_is_left() -> None:
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        page = int(params_of(request)["page"])
        jobs = [himalayas_job(page * 100 + number) for number in range(20)]
        return json_response(himalayas_page(jobs, 1000))

    source = FakeSource(route, clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    pages = [batch for batch in batches if batch.finished_step is None]
    assert len(source.requests) == 10
    assert [batch.more_left for batch in pages] == [False] * 9 + [True]


def test_a_step_that_reached_the_page_limit_is_finished() -> None:
    # RF-09: reaching the app's own limit of 10 pages finishes the step, because reading it
    # again would give the same pages. The step is the worldwide query, the only one here.
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        page = int(params_of(request)["page"])
        jobs = [himalayas_job(page * 100 + number) for number in range(20)]
        return json_response(himalayas_page(jobs, 1000))

    source = FakeSource(route, clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    assert [batch.finished_step for batch in batches if batch.finished_step] == ["worldwide"]
    assert any(batch.more_left for batch in batches), "the limit must still say more is left"
    assert batches[-1].finished_step == "worldwide"


def test_only_terms_places_and_page_are_sent() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock)

    assert source.requests
    for request in source.requests:
        assert set(params_of(request)) <= ALLOWED_PARAMS
        assert request.url.scheme == "https"
        assert request.url.host == "himalayas.app"
        assert request.headers["user-agent"].startswith("python-httpx/")
        assert "cookie" not in request.headers
        assert "Mi perfil" not in str(request.url)


def test_offer_has_the_shape_of_the_spec_and_unchanged_links() -> None:
    clock = FakeClock()
    job = himalayas_job(
        7,
        salaryPeriod="monthly",
        guid="https://example.com/himalayas/7?ref=a%20b&x=1",
        applicationLink="https://example.com/apply/7?utm=1&b=%C3%A9",
        description="<p>Build <b>APIs</b> &amp; tools.</p>",
    )
    source = FakeSource(lambda r: json_response(himalayas_page([job])), clock)
    batches = _read(source, clock, areas=NO_PLACES)
    offer = batches[0].offers[0]

    assert_same_shape(offer)
    assert offer.title == "Backend Developer"
    assert offer.company == "Example Company 7"
    assert offer.description == "Build APIs & tools."
    assert offer.source.source == "himalayas"
    assert offer.source.external_id == job["guid"]
    assert offer.source.page_url == job["guid"]
    assert offer.source.apply_url == job["applicationLink"]
    assert offer.salary_min == 50_000
    assert offer.salary_max == 70_000
    assert offer.salary_currency == "EUR"
    assert offer.salary_period == "monthly"
    assert offer.seniority == "Senior"
    assert offer.contract_type == "Full Time"
    assert offer.posted_on is not None and offer.posted_on.isoformat() == "2026-12-31"
    assert offer.closes_on is not None and offer.closes_on.isoformat() == "2027-01-31"


def test_entries_without_title_or_link_are_skipped_and_counted() -> None:
    clock = FakeClock()
    jobs: list[Any] = [
        himalayas_job(1),
        himalayas_job(2, title=""),
        himalayas_job(3, title=None),
        himalayas_job(4, guid=None),
        "not an object",
        himalayas_job(5),
    ]
    source = FakeSource(_one_page(jobs), clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    assert sum(batch.skipped for batch in batches) == 4
    assert [offer.source.page_url for batch in batches for offer in batch.offers] == [
        "https://example.com/himalayas/1",
        "https://example.com/himalayas/5",
    ]


def test_closed_offers_are_left_out() -> None:
    clock = FakeClock()
    jobs = [
        himalayas_job(1, expiryDate=NOW_UNIX - 1),
        himalayas_job(2, expiryDate=NOW_UNIX),
        himalayas_job(3, expiryDate=NOW_UNIX + ONE_MONTH_UNIX),
    ]
    source = FakeSource(_one_page(jobs), clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    assert [o.source.external_id for b in batches for o in b.offers] == [
        "https://example.com/himalayas/3"
    ]


def test_the_same_offer_is_given_once_in_a_run() -> None:
    clock = FakeClock()
    job = himalayas_job(1)

    def route(request: httpx.Request) -> httpx.Response:
        if params_of(request).get("country") in ("ES", "FR"):
            page = params_of(request)["page"]
            return json_response(himalayas_page([job, job] if page == "1" else []))
        return _empty(request)

    source = FakeSource(route, clock)
    batches = _read(source, clock, areas=SearchAreas(False, (), ("ES", "FR")))

    assert sum(len(batch.offers) for batch in batches) == 1


def test_unknown_place_is_reported_once_and_is_never_the_whole_world() -> None:
    clock = FakeClock()
    jobs = [
        himalayas_job(1, locationRestrictions=["Atlantis", "Spain"]),
        himalayas_job(2, locationRestrictions=["Atlantis"]),
    ]
    source = FakeSource(lambda r: json_response(himalayas_page(jobs)), clock)
    batches = _read(source, clock, areas=NO_PLACES)

    offers = [offer for batch in batches for offer in batch.offers]
    assert [o.worldwide for o in offers] == [False, False]
    assert offers[0].countries == ("ES",)
    assert offers[1].countries == ()
    reported = [place for batch in batches for place in batch.unknown_places]
    assert reported == ["Atlantis"]


@pytest.mark.parametrize(
    ("restrictions", "worldwide"),
    [([], True), ("Anywhere", False), (None, False), (["Anywhere"], True)],
)
def test_only_an_empty_list_is_the_whole_world(restrictions: Any, worldwide: bool) -> None:
    clock = FakeClock()
    job = himalayas_job(1, locationRestrictions=restrictions)
    source = FakeSource(lambda r: json_response(himalayas_page([job])), clock)
    offer = _read(source, clock, areas=NO_PLACES)[0].offers[0]

    assert offer.worldwide is worldwide
    if not worldwide:
        assert offer.countries == ()
        assert offer.regions == ()


def test_answer_without_a_jobs_list_is_bad_answer() -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: json_response({"jobs": "none"}), clock)
    with pytest.raises(OfferSourceUnavailableError) as raised:
        _read(source, clock, areas=NO_PLACES)
    assert raised.value.reason == "bad_answer"


def test_failure_keeps_the_batches_already_read() -> None:
    clock = FakeClock()
    page_one = [himalayas_job(number) for number in range(20)]

    def route(request: httpx.Request) -> httpx.Response:
        if params_of(request)["page"] == "1":
            return json_response(himalayas_page(page_one, 100))
        return json_response({}, status=500)

    source = FakeSource(route, clock)
    batches: list[OfferBatch] = []
    with pytest.raises(OfferSourceUnavailableError) as raised:
        for batch in _fetcher(source, clock).fetch((SERVER_TERM,), NO_PLACES):
            batches.append(batch)

    assert len(batches) == 1
    assert len(batches[0].offers) == 20
    assert raised.value.reason == "no_answer"


def test_a_bad_field_leaves_only_that_field_out() -> None:
    clock = FakeClock()
    job = himalayas_job(
        1,
        minSalary=90_000,
        pubDate="yesterday",
        expiryDate="soon",
        applicationLink="ftp://example.com/apply",
        companyName="   ",
        seniority=[None, 3],
        description=None,
    )
    source = FakeSource(lambda r: json_response(himalayas_page([job])), clock)
    offer = _read(source, clock, areas=NO_PLACES)[0].offers[0]

    assert offer.title == "Backend Developer"
    assert offer.company is None
    assert offer.salary_min is None
    assert offer.salary_max is None
    assert offer.posted_on is None
    assert offer.closes_on is None
    assert offer.source.apply_url is None
    assert offer.seniority is None
    assert offer.description is None


def test_values_fit_the_offers_table() -> None:
    clock = FakeClock()
    jobs = [
        himalayas_job(1, minSalary=-5, maxSalary=1e12),
        himalayas_job(2, currency="eur", salaryPeriod="fortnight"),
        himalayas_job(3, description="   "),
        himalayas_job(4, title="\x00 Backend\ud800 Developer"),
        himalayas_job(5, locationRestrictions=["Spain", "Anywhere"]),
    ]
    source = FakeSource(lambda r: json_response(himalayas_page(jobs)), clock)
    offers = [o for b in _read(source, clock, areas=NO_PLACES) for o in b.offers]

    assert len(offers) == 5
    for offer in offers:
        _assert_fits_table(offer)
    assert offers[4].worldwide and offers[4].countries == ()
    assert offers[3].title == "Backend Developer"


def _assert_fits_table(offer: FoundOffer) -> None:
    assert offer.title.strip() == offer.title != ""
    assert offer.company is None or offer.company.strip() != ""
    assert offer.description is None or offer.description.strip() != ""
    if offer.salary_min is not None:
        assert 0 <= offer.salary_min <= 9_999_999_999.99
    if offer.salary_max is not None:
        assert 0 <= offer.salary_max <= 9_999_999_999.99
    if offer.salary_min is not None and offer.salary_max is not None:
        assert offer.salary_min <= offer.salary_max
    assert offer.salary_currency is None or len(offer.salary_currency) == 3
    assert offer.source.page_url.startswith(("http://", "https://"))
    assert offer.source.apply_url is None or offer.source.apply_url.startswith("https://")
    if offer.worldwide:
        assert offer.regions == () and offer.countries == ()


HOSTILE_VALUES: list[Any] = [
    None,
    [],
    {},
    True,
    -1,
    1e300,
    10**30,
    "\x00",
    "\ud800",
    "<script>x</script>",
    ["a", None],
    {"nested": [1]},
    "not a date",
]
FIELDS = sorted(set(himalayas_job(1)) - {"title", "guid"})


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", HOSTILE_VALUES, ids=repr)
def test_one_bad_value_keeps_the_offer(field: str, value: Any) -> None:
    clock = FakeClock()
    job = himalayas_job(1, **{field: value})
    source = FakeSource(_one_page([job]), clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    offers = [offer for batch in batches for offer in batch.offers]
    if field == "expiryDate" and value == -1:
        # An expiry one second before 1970 is a past date: the offer is closed.
        assert offers == []
        return
    assert len(offers) == 1
    assert offers[0].title == "Backend Developer"
    _assert_fits_table(offers[0])


@pytest.mark.parametrize(
    "guid",
    ["ftp://example.com/job", "https://", "https://[::1", "https://a b/"],
)
def test_entry_with_a_bad_page_link_is_skipped_and_counted(guid: str) -> None:
    clock = FakeClock()
    source = FakeSource(_one_page([himalayas_job(1), himalayas_job(2, guid=guid)]), clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    assert sum(batch.skipped for batch in batches) == 1
    assert [offer.source.page_url for batch in batches for offer in batch.offers] == [
        "https://example.com/himalayas/1",
    ]


@pytest.mark.parametrize(
    "application_link",
    ["ftp://example.com/apply", "https://", "https://[::1"],
)
def test_bad_application_link_keeps_the_offer_without_it(application_link: str) -> None:
    clock = FakeClock()
    job = himalayas_job(1, applicationLink=application_link)
    source = FakeSource(_one_page([job]), clock)
    batches = _read(source, clock, titles=ONE_TERM, areas=NO_PLACES)

    offers = [offer for batch in batches for offer in batch.offers]
    assert sum(batch.skipped for batch in batches) == 0
    assert len(offers) == 1
    assert offers[0].source.apply_url is None
    assert offers[0].source.page_url == "https://example.com/himalayas/1"


def test_the_worldwide_query_is_the_first_one_before_any_country() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=ONE_TERM, areas=EUROPE)

    first = params_of(source.requests[0])
    assert first == {"q": "Backend Developer", "worldwide": "true", "page": "1"}


def test_countries_go_chosen_first_then_large_markets_then_the_rest_by_code() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=ONE_TERM, areas=SearchAreas(False, ("europe",), ("PT", "ES")))

    asked = [params_of(r)["country"] for r in source.requests if "country" in params_of(r)]
    large = ("DE", "GB", "FR", "PL", "NL", "IT")
    by_size = (
        "RU",
        "UA",
        "RO",
        "CZ",
        "SE",
        "CH",
        "BY",
        "HU",
        "BE",
        "GR",
        "AT",
        "RS",
        "BG",
        "DK",
        "NO",
        "FI",
        "SK",
        "IE",
        "HR",
        "LT",
        "BA",
        "AL",
        "SI",
        "MD",
        "LV",
        "MK",
        "EE",
        "CY",
    )
    rest = sorted(REGION_COUNTRIES["europe"] - {"PT", "ES", *large, *by_size})
    assert asked == ["ES", "PT", *large, *by_size, *rest]


def test_every_term_of_a_country_is_asked_before_the_next_country() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=(SERVER_TERM,), areas=SearchAreas(False, (), ("ES", "PT")))

    pairs = [
        (params_of(r)["country"], params_of(r)["q"])
        for r in source.requests
        if "country" in params_of(r)
    ]
    assert pairs == [
        ("ES", "Backend Developer"),
        ("ES", "Server Developer"),
        ("PT", "Backend Developer"),
        ("PT", "Server Developer"),
    ]


def test_each_batch_says_how_many_countries_are_done_and_in_total() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    batches = _read(
        source, clock, titles=(SERVER_TERM,), areas=SearchAreas(False, (), ("ES", "PT"))
    )

    progress = [(batch.countries_done, batch.countries_total) for batch in batches]
    # The worldwide step (two terms and its end) comes first. Each country then counts
    # once its step ends: ES (two terms and its end), then PT.
    assert progress == [(0, 2)] * 5 + [(1, 2)] * 3 + [(2, 2)]


def test_a_country_answered_with_400_is_reported_and_its_other_terms_are_not_asked() -> None:
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        if params_of(request).get("country") == "PT":
            return json_response({"error": "unknown"}, status=400)
        return _empty(request)

    source = FakeSource(route, clock)
    batches = _read(
        source, clock, titles=(SERVER_TERM,), areas=SearchAreas(False, (), ("ES", "PT"))
    )

    pt_requests = [r for r in source.requests if params_of(r).get("country") == "PT"]
    assert len(pt_requests) == 1
    reported = [batch for batch in batches if batch.unknown_places]
    assert [batch.unknown_places for batch in reported] == [("PT",)]
    assert (reported[0].countries_done, reported[0].countries_total) == (1, 2)
    spanish = [r for r in source.requests if params_of(r).get("country") == "ES"]
    assert len(spanish) == 2


def test_the_whole_world_has_no_countries_and_a_total_of_zero() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    batches = _read(source, clock, titles=(SERVER_TERM,), areas=WORLDWIDE)

    assert batches
    assert {(batch.countries_done, batch.countries_total) for batch in batches} == {(0, 0)}
