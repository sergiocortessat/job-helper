"""Marks with a search profile through the routes, with the real database. Offers are fictional."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from offer_data import (
    NO_FILTERS,
    NOW,
    add_cv,
    make_evaluation,
    make_offer,
    make_source,
)

from job_helper import main
from job_helper.domain.offers.offer import CopyDetails
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas, SearchProfile
from job_helper.infrastructure.database.offers import PostgresOfferStore
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore

JOB_TEXT = " ".join(f"skill{number}" for number in range(100))


@pytest.fixture
def new_client(empty_database, database_url, monkeypatch, api_engines):
    monkeypatch.setattr(main, "load_database_url", lambda _root: database_url)
    return lambda: TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0])


@pytest.fixture
def store(empty_database):
    return PostgresOfferStore(empty_database)


def _profile_in(engine, *, work_country, countries=(), regions=("europe",), name="Marks"):
    profile = SearchProfile(
        id=uuid4(),
        name=name,
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=add_cv(engine),
        work_country=work_country,
        job_titles=(JobTitle("Backend developer", ()),),
        filters=NO_FILTERS,
        search_areas=SearchAreas(worldwide=False, regions=regions, countries=countries),
        looking_for="Remote Python jobs",
    )
    PostgresSearchProfileStore(engine).add(profile)
    return profile


def _offer(store, *, title="Backend engineer - Warsaw, Poland", status="dismissed", **changes):
    fields = {
        "title": title,
        "company": "Example Labs",
        "countries": ("PL",),
        "regions": ("europe",),
        "description": JOB_TEXT,
        "status": status,
        "status_changed_at": NOW,
        "sources": (make_source(str(uuid4())),),
    }
    offer = make_offer(**(fields | changes))
    store.add(offer)
    return offer


def _copy(external_id, code):
    """A fictional link of an ad, with the one country it names."""
    return replace(
        make_source(external_id),
        details=CopyDetails(False, (), (code,), JOB_TEXT, None),
    )


def _evaluate(store, offer, profile, *, passed=True):
    rule = None if passed else "title words"
    store.add_evaluation(make_evaluation(offer.id, profile.id, passed=passed, excluded_rule=rule))


def _listed(client, profile_id) -> dict[str, str]:
    rows = client.get(f"/search-profiles/{profile_id}/offers").json()["offers"]
    return {row["id"]: row["status"] for row in rows}


def _closed_yesterday() -> datetime:
    return datetime.now(UTC).date() - timedelta(days=1)


# A mark with a profile: `new` only when that profile lists the offer as new.


@pytest.mark.parametrize(
    ("evaluated", "passed", "closes_on", "expected"),
    [
        (True, True, None, "new"),
        (False, None, None, "saved"),
        (True, False, None, "saved"),
        (True, True, "yesterday", "saved"),
    ],
    ids=["listed", "not-evaluated", "failed-the-profile", "closed"],
)
def test_back_to_new_with_a_profile_is_new_only_when_that_profile_lists_it(
    new_client, store, empty_database, evaluated, passed, closes_on, expected
):
    profile = _profile_in(empty_database, work_country="PL")
    offer = _offer(store, closes_on=_closed_yesterday() if closes_on else None)
    if evaluated:
        _evaluate(store, offer, profile, passed=passed)

    response = new_client().post(
        f"/offers/{offer.id}/mark", json={"status": "new", "profile_id": str(profile.id)}
    )

    assert response.status_code == 200
    assert response.json()["status"] == expected


def test_back_to_new_without_a_profile_is_new_whatever_the_evaluation(
    new_client, store, empty_database
):
    profile = _profile_in(empty_database, work_country="PL")
    offer = _offer(store)
    _evaluate(store, offer, profile, passed=False)

    response = new_client().post(f"/offers/{offer.id}/mark", json={"status": "new"})

    assert response.status_code == 200
    assert response.json()["status"] == "new"


def test_a_saved_offer_stays_in_the_list_of_the_profile_after_going_back(
    new_client, store, empty_database
):
    profile = _profile_in(empty_database, work_country="PL")
    offer = _offer(store)
    client = new_client()

    client.post(f"/offers/{offer.id}/mark", json={"status": "new", "profile_id": str(profile.id)})

    assert _listed(client, profile.id) == {str(offer.id): "saved"}


def test_a_mark_with_an_unknown_profile_answers_404_and_changes_nothing(
    new_client, store, empty_database
):
    offer = _offer(store)

    response = new_client().post(
        f"/offers/{offer.id}/mark", json={"status": "new", "profile_id": str(uuid4())}
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SEARCH_PROFILE_NOT_FOUND"
    assert store.load(offer.id).status == "dismissed"


def test_a_mark_of_a_missing_offer_with_a_profile_answers_404(new_client, empty_database):
    profile = _profile_in(empty_database, work_country="PL")

    response = new_client().post(
        f"/offers/{uuid4()}/mark", json={"status": "new", "profile_id": str(profile.id)}
    )

    assert response.status_code == 404


# Several marks with a profile: which ones went to `saved`.


def test_the_bulk_back_to_new_reports_which_offers_went_to_saved(new_client, store, empty_database):
    profile = _profile_in(empty_database, work_country="PL")
    listed = _offer(store, title="Engineer - Town1, Poland")
    not_evaluated = _offer(store, title="Engineer - Town2, Poland")
    closed = _offer(store, title="Engineer - Town3, Poland", closes_on=_closed_yesterday())
    for offer in (listed, closed):
        _evaluate(store, offer, profile)

    body = (
        new_client()
        .post(
            "/offers/mark",
            json={
                "offer_ids": [str(offer.id) for offer in (listed, not_evaluated, closed)],
                "status": "new",
                "profile_id": str(profile.id),
            },
        )
        .json()
    )

    assert sorted(body["changed_ids"]) == sorted(
        str(offer.id) for offer in (listed, not_evaluated, closed)
    )
    assert sorted(body["saved_ids"]) == sorted(str(offer.id) for offer in (not_evaluated, closed))


def test_the_bulk_back_to_new_without_a_profile_saves_nothing(new_client, store):
    offer = _offer(store)

    body = (
        new_client()
        .post("/offers/mark", json={"offer_ids": [str(offer.id)], "status": "new"})
        .json()
    )

    assert body == {"changed_ids": [str(offer.id)], "saved_ids": []}


def test_the_bulk_mark_with_an_unknown_profile_answers_404(new_client, store):
    offer = _offer(store)

    response = new_client().post(
        "/offers/mark",
        json={"offer_ids": [str(offer.id)], "status": "new", "profile_id": str(uuid4())},
    )

    assert response.status_code == 404
    assert store.load(offer.id).status == "dismissed"


def test_a_bulk_mark_with_a_profile_is_refused_above_500_offers(new_client, empty_database):
    profile = _profile_in(empty_database, work_country="PL")

    response = new_client().post(
        "/offers/mark",
        json={
            "offer_ids": [str(uuid4()) for _ in range(501)],
            "status": "new",
            "profile_id": str(profile.id),
        },
    )

    assert response.status_code == 422


# A mark for a profile while a batch is saved, in both orders.


@pytest.mark.parametrize("batch_first", [True, False], ids=["batch-then-mark", "mark-then-batch"])
def test_a_mark_and_a_batch_with_a_profile_end_in_the_same_state_in_both_orders(
    new_client, store, empty_database, batch_first
):
    profile = _profile_in(empty_database, work_country="PL")
    first = _offer(store, title="Engineer - Town1, Poland")
    second = _offer(store, title="Engineer - Town2, Poland")
    third = _offer(store, title="Engineer - Town3, Poland")
    _evaluate(store, first, profile)
    _evaluate(store, second, profile)
    client = new_client()
    ids = [str(offer.id) for offer in (first, second, third)]

    def batch():
        return client.post(
            "/offers/mark",
            json={"offer_ids": ids, "status": "new", "profile_id": str(profile.id)},
        ).json()

    def single():
        return client.post(
            f"/offers/{first.id}/mark",
            json={"status": "applied", "profile_id": str(profile.id)},
        )

    if batch_first:
        saved = batch()["saved_ids"]
        assert single().status_code == 200
    else:
        assert single().status_code == 200
        saved = batch()["saved_ids"]

    # The applied offer is not dismissed, so the batch leaves it as it is.
    assert str(third.id) in saved
    assert str(first.id) not in saved
    assert _listed(client, profile.id) == {
        str(first.id): "applied",
        str(second.id): "new",
        str(third.id): "saved",
    }


def test_an_offer_is_never_in_no_list_after_any_mark_with_a_profile(
    new_client, store, empty_database
):
    profile = _profile_in(empty_database, work_country="PL")
    client = new_client()
    sequence = ("saved", "applied", "interview", "offer", "rejected", "dismissed", "new")
    for passed in (None, False, True):
        offer = _offer(store, status="new")
        if passed is not None:
            _evaluate(store, offer, profile, passed=passed)
        for status in sequence:
            client.post(
                f"/offers/{offer.id}/mark",
                json={"status": status, "profile_id": str(profile.id)},
            )
            assert str(offer.id) in _listed(client, profile.id), (passed, status)


# The rows of the list: closing, countries, places and the links of a group.


def test_a_closed_saved_offer_is_listed_with_closed_true_and_an_open_one_with_false(
    new_client, store, empty_database
):
    profile = _profile_in(empty_database, work_country="PL")
    closed = _offer(store, status="saved", closes_on=_closed_yesterday())
    open_offer = _offer(store, status="saved", title="Engineer - Town1, Poland")
    client = new_client()

    rows = {
        row["id"]: row
        for row in client.get(f"/search-profiles/{profile.id}/offers").json()["offers"]
    }

    assert rows[str(closed.id)]["closed"] is True
    assert rows[str(open_offer.id)]["closed"] is False


def test_the_countries_of_a_row_come_in_the_order_of_the_profile(new_client, store, empty_database):
    profile = _profile_in(
        empty_database, work_country="PL", countries=("ES",), regions=(), name="Order"
    )
    offer = _offer(
        store,
        status="saved",
        countries=("AT", "DE", "ES", "PL"),
        regions=(),
    )
    client = new_client()

    [row] = [
        row
        for row in client.get(f"/search-profiles/{profile.id}/offers").json()["offers"]
        if row["id"] == str(offer.id)
    ]

    assert row["countries"] == ["PL", "ES", "AT", "DE"]
    # The filter's countries are kept sorted by code in the store, not in the profile's order.
    assert row["open_countries"] == ["AT", "DE", "ES", "PL"]


def test_a_region_in_an_offer_opens_more_than_its_named_country(new_client, store, empty_database):
    profile = _profile_in(empty_database, work_country="PL", name="Region")
    offer = _offer(store, status="saved", countries=("PL",), regions=("europe",))

    [row] = [
        row
        for row in new_client().get(f"/search-profiles/{profile.id}/offers").json()["offers"]
        if row["id"] == str(offer.id)
    ]

    assert "PL" in row["open_countries"]
    assert len(row["open_countries"]) > 1


def test_the_profile_list_says_the_work_country_and_null_without_one(new_client, empty_database):
    with_country = _profile_in(empty_database, work_country="PL", name="Has country")
    without_country = _profile_in(empty_database, work_country=None, name="No country")
    client = new_client()

    assert client.get(f"/search-profiles/{with_country.id}/offers").json()["work_country"] == "PL"
    assert (
        client.get(f"/search-profiles/{without_country.id}/offers").json()["work_country"] is None
    )


@pytest.mark.parametrize(
    ("titles", "place", "has_city"),
    [
        (("Engineer (Remote, Hourly, Ireland)", "Engineer (Hourly, Ireland)"), "Ireland", False),
        # Both fit the same; the newer ad (Krakow, added one minute later) comes first.
        (("Engineer - Warsaw, Poland", "Engineer - Krakow, Poland"), "Krakow, Poland", True),
    ],
    ids=["not-places-are-left-out", "city-and-country"],
)
def test_a_group_has_the_place_of_its_first_ad_and_the_city_flag(
    new_client, store, empty_database, titles, place, has_city
):
    profile = _profile_in(empty_database, work_country="IE", name="Places")
    for number, title in enumerate(titles):
        offer = _offer(
            store,
            title=title,
            status="new",
            description=JOB_TEXT,
            added_at=NOW + timedelta(minutes=number),
        )
        _evaluate(store, offer, profile)

    [row] = new_client().get(f"/search-profiles/{profile.id}/offers").json()["offers"]

    assert row["group"]["place"] == place
    assert row["group"]["place"] == row["group"]["ads"][0]["place"]
    assert row["group"]["place_has_city"] is has_city
    assert row["group"]["title"] == "Engineer"
    assert row["group"]["ad_count"] == 2


def test_each_ad_of_a_group_has_its_links_best_for_the_profile_first(
    new_client, store, empty_database
):
    profile = _profile_in(empty_database, work_country="PL", name="Links")
    for number in range(2):
        offer = _offer(
            store,
            title=f"Engineer - Town{number}, Poland",
            status="new",
            description=JOB_TEXT,
            sources=(_copy(f"ad{number}-de", "DE"), _copy(f"ad{number}-pl", "PL")),
            added_at=NOW + timedelta(minutes=number),
        )
        _evaluate(store, offer, profile)

    [row] = new_client().get(f"/search-profiles/{profile.id}/offers").json()["offers"]

    assert row["group"]["ad_count"] == 2
    for ad in row["group"]["ads"]:
        page_urls = [link["page_url"] for link in ad["links"]]
        assert len(page_urls) == 2
        assert all(url.startswith("https://") for url in page_urls)
        assert page_urls[0].endswith("-pl")
        assert page_urls[1].endswith("-de")
