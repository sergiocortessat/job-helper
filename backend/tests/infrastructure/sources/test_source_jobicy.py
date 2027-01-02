"""The Jobicy reader: one request per group of terms, cursor paging, places and fields."""

from typing import Any

import httpx
import pytest
from source_fakes import (
    EUROPE,
    NOW,
    FakeClock,
    FakeSource,
    assert_same_shape,
    jobicy_job,
    json_response,
    params_of,
)

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas
from job_helper.infrastructure.sources.jobicy import JobicyFetcher
from job_helper.shared.errors import OfferSourceUnavailableError

BACKEND = JobTitle(title="Backend Developer", synonyms=("Server Developer",))
NO_PLACES = SearchAreas(worldwide=False, regions=(), countries=())
WORLDWIDE = SearchAreas(worldwide=True, regions=(), countries=())
ALLOWED_PARAMS = {"count", "geo", "tag", "cursor"}


def _fetcher(source: FakeSource, clock: FakeClock) -> JobicyFetcher:
    return JobicyFetcher(
        transport=httpx.MockTransport(source),
        clock=clock.now,
        sleep=clock.sleep,
        now=lambda: NOW,
    )


def _read(
    source: FakeSource,
    clock: FakeClock,
    titles: tuple[JobTitle, ...] = (BACKEND,),
    areas: SearchAreas = EUROPE,
) -> list[OfferBatch]:
    return list(_fetcher(source, clock).fetch(titles, areas))


def _page(jobs: list[Any], has_more: bool, cursor: str | None) -> httpx.Response:
    body: dict[str, Any] = {"jobCount": len(jobs), "hasMore": has_more, "jobs": jobs}
    if cursor is not None:
        body["nextCursor"] = cursor
    return json_response(body)


def _empty(request: httpx.Request) -> httpx.Response:
    return _page([], False, None)


def test_one_request_and_its_next_pages_by_cursor_with_the_same_filters() -> None:
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        given = params_of(request).get("cursor")
        number = 0 if given is None else int(given.removeprefix("c"))
        return _page([jobicy_job(number + 1)], True, f"c{number + 1}")

    source = FakeSource(route, clock)
    batches = _read(source, clock)

    assert len(source.requests) == 5
    cursors = [params_of(request).get("cursor") for request in source.requests]
    assert cursors == [None, "c1", "c2", "c3", "c4"]
    first = {k: v for k, v in params_of(source.requests[0]).items()}
    for request in source.requests[1:]:
        params = params_of(request)
        assert {k: v for k, v in params.items() if k != "cursor"} == first
    assert [batch.more_left for batch in batches] == [False] * 4 + [True]


def test_all_terms_and_places_go_in_one_first_request() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock)

    assert len(source.requests) == 1
    params = params_of(source.requests[0])
    assert params["tag"] == "Backend Developer,Server Developer"
    geo = set(params["geo"].split(","))
    assert {"europe", "emea", "uk", "switzerland", "norway", "ukraine", "cyprus"} <= geo
    assert "germany" in geo
    assert "russia" not in geo


def test_a_stop_without_cursor_ends_the_reading() -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: _page([jobicy_job(1)], False, None), clock)
    batches = _read(source, clock)

    assert len(source.requests) == 1
    assert [batch.more_left for batch in batches] == [False]


def test_more_without_a_cursor_stops_and_says_more_is_left() -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: _page([jobicy_job(1)], True, None), clock)
    batches = _read(source, clock)

    assert len(source.requests) == 1
    assert [batch.more_left for batch in batches] == [True]


def test_more_with_an_empty_cursor_stops_and_says_more_is_left() -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: _page([jobicy_job(1)], True, ""), clock)
    batches = _read(source, clock)

    assert len(source.requests) == 1
    assert batches[-1].more_left


def test_worldwide_sends_no_place() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, areas=WORLDWIDE)

    assert "geo" not in params_of(source.requests[0])


@pytest.mark.parametrize(
    ("countries", "geo"),
    [
        (("GB",), {"uk", "europe", "emea"}),
        (("US",), {"usa"}),
        (("TR",), {"turkiye", "emea", "apac"}),
    ],
)
def test_countries_use_jobicy_names(countries: tuple[str, ...], geo: set[str]) -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, areas=SearchAreas(False, (), countries))

    assert geo <= set(params_of(source.requests[0])["geo"].split(","))


def test_a_term_with_commas_and_quotes_is_joined_with_spaces() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=(JobTitle(title='Dev, "Ops"', synonyms=()),))

    assert params_of(source.requests[0])["tag"] == "Dev Ops"


def test_terms_are_split_into_groups_of_at_most_140_characters() -> None:
    clock = FakeClock()
    titles = tuple(
        JobTitle(title=f"Role number {n:02d} with a long name", synonyms=()) for n in range(12)
    )
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=titles)

    tags = [params_of(request)["tag"] for request in source.requests]
    assert len(tags) >= 3
    assert all(len(tag) <= 140 for tag in tags)
    joined = ",".join(tags).split(",")
    assert {title.title for title in titles} <= set(joined)


def test_a_term_over_140_characters_is_cut_at_a_whole_word() -> None:
    clock = FakeClock()
    long_term = " ".join(["word"] * 40)
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=(JobTitle(title=long_term, synonyms=()),))

    tag = params_of(source.requests[0])["tag"]
    assert len(tag) == 139
    assert tag.split(" ") == ["word"] * 28


def test_a_group_shorter_than_two_characters_sends_no_tag() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock, titles=(JobTitle(title="C", synonyms=()),))

    assert "tag" not in params_of(source.requests[0])


def test_only_terms_places_count_and_cursor_are_sent() -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    _read(source, clock)

    for request in source.requests:
        assert set(params_of(request)) <= ALLOWED_PARAMS
        assert request.url.scheme == "https"
        assert request.url.host == "jobicy.com"
        assert request.url.path == "/api/jobs"
        assert request.headers["user-agent"].startswith("python-httpx/")
        assert "cookie" not in request.headers


def test_offer_has_the_shape_of_the_spec_and_unchanged_links() -> None:
    clock = FakeClock()
    job = jobicy_job(3, url="https://example.com/jobicy/3?src=a%20b&x=1")
    source = FakeSource(lambda r: _page([job], False, None), clock)
    offer = _read(source, clock)[0].offers[0]

    assert_same_shape(offer)
    assert offer.source.source == "jobicy"
    assert offer.source.external_id == "1003"
    assert offer.source.page_url == "https://example.com/jobicy/3?src=a%20b&x=1"
    assert offer.source.apply_url is None
    assert offer.description == "Write the services."
    assert offer.countries == ("ES",)
    assert offer.worldwide is False
    assert offer.seniority == "Senior"
    assert offer.contract_type == "full-time"
    assert offer.salary_period == "annual"
    assert offer.posted_on is not None and offer.posted_on.isoformat() == "2026-12-30"
    assert offer.closes_on is not None and offer.closes_on.isoformat() == "2027-01-30"


def test_any_level_is_no_level() -> None:
    clock = FakeClock()
    job = jobicy_job(4, jobLevel="Any")
    source = FakeSource(lambda r: _page([job], False, None), clock)
    offer = _read(source, clock)[0].offers[0]

    assert offer.seniority is None


def test_entries_without_id_link_or_title_are_skipped_and_counted() -> None:
    clock = FakeClock()
    jobs: list[Any] = [
        jobicy_job(1),
        jobicy_job(2, id=None),
        jobicy_job(3, url=""),
        jobicy_job(4, jobTitle="  "),
        jobicy_job(5, id=True),
        jobicy_job(6),
    ]
    source = FakeSource(lambda r: _page(jobs, False, None), clock)
    batches = _read(source, clock)

    assert sum(batch.skipped for batch in batches) == 4
    assert [o.source.external_id for b in batches for o in b.offers] == ["1001", "1006"]


def test_unknown_place_is_reported_and_never_the_whole_world() -> None:
    clock = FakeClock()
    job = jobicy_job(8, jobGeo="Atlantis, Spain")
    source = FakeSource(lambda r: _page([job], False, None), clock)
    batches = _read(source, clock, areas=NO_PLACES)
    offer = batches[0].offers[0]

    assert offer.worldwide is False
    assert offer.countries == ("ES",)
    assert batches[0].unknown_places == ("Atlantis",)


def test_a_bad_cursor_page_keeps_the_earlier_batch() -> None:
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        if "cursor" in params_of(request):
            return json_response(["not", "an", "object"])
        return _page([jobicy_job(1)], True, "c1")

    source = FakeSource(route, clock)
    batches: list[OfferBatch] = []
    with pytest.raises(OfferSourceUnavailableError) as raised:
        for batch in _fetcher(source, clock).fetch((BACKEND,), EUROPE):
            batches.append(batch)

    assert len(batches) == 1
    assert len(batches[0].offers) == 1
    assert raised.value.reason == "bad_answer"


def test_pages_are_a_second_apart() -> None:
    clock = FakeClock()

    def route(request: httpx.Request) -> httpx.Response:
        given = params_of(request).get("cursor")
        number = 0 if given is None else int(given.removeprefix("c"))
        return _page([], True, f"c{number + 1}")

    source = FakeSource(route, clock)
    _read(source, clock)

    assert len(source.times) == 5
    gaps = [later - earlier for earlier, later in zip(source.times, source.times[1:], strict=False)]
    assert all(gap >= 1.0 for gap in gaps)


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
    "2027-13-40T99:00:00",
]
FIELDS = sorted(set(jobicy_job(1)) - {"jobTitle", "id", "url"})


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", HOSTILE_VALUES, ids=repr)
def test_one_bad_value_keeps_the_offer(field: str, value: Any) -> None:
    clock = FakeClock()
    job = jobicy_job(1, **{field: value})
    source = FakeSource(lambda r: _page([job], False, None), clock)
    batches = _read(source, clock, titles=(BACKEND,), areas=NO_PLACES)

    offers = [offer for batch in batches for offer in batch.offers]
    assert len(offers) == 1
    assert offers[0].title == "Backend Developer"
    assert offers[0].source.page_url == "https://example.com/jobicy/1"


@pytest.mark.parametrize("url", ["ftp://example.com/job", "https://", "https://[::1"])
def test_entry_with_a_bad_page_link_is_skipped_and_counted(url: str) -> None:
    clock = FakeClock()
    jobs: list[Any] = [jobicy_job(1), jobicy_job(2, url=url)]
    source = FakeSource(lambda r: _page(jobs, False, None), clock)
    batches = _read(source, clock)

    assert sum(batch.skipped for batch in batches) == 1
    assert [offer.source.external_id for batch in batches for offer in batch.offers] == ["1001"]


@pytest.mark.parametrize("areas", [EUROPE, WORLDWIDE])
def test_jobicy_has_no_countries_to_count(areas: SearchAreas) -> None:
    clock = FakeClock()
    source = FakeSource(_empty, clock)
    batches = _read(source, clock, areas=areas)

    assert batches
    assert {(batch.countries_done, batch.countries_total) for batch in batches} == {(0, 0)}
