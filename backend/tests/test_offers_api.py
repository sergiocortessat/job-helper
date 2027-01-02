"""The offer routes with the real database, as the person uses them. Offers are fictional."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from offer_data import (
    LATER,
    NO_FILTERS,
    NOW,
    add_cv,
    add_profile,
    make_evaluation,
    make_offer,
    make_source,
)

from job_helper import main
from job_helper.domain.offers.offer import CopyDetails
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas, SearchProfile
from job_helper.infrastructure.database.offers import PostgresOfferStore
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore

MARKER = "private-marker-5519"
UNREACHABLE_DATABASE = "postgresql://127.0.0.1:1/job_helper_test"
CONTRACT = Path(__file__).resolve().parent.parent / "openapi.json"
LIST_FIELDS = {
    "id",
    "title",
    "company",
    "worldwide",
    "regions",
    "countries",
    "workplace",
    "status",
    "posted_on",
    "added_at",
    "status_changed_at",
    "notices",
    "closed",
    "open_countries",
    "group",
}


@pytest.fixture
def new_client(empty_database, database_url, monkeypatch, api_engines):
    """Each call starts the API again, as after a restart."""
    monkeypatch.setattr(main, "load_database_url", lambda _root: database_url)
    return lambda: TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0])


@pytest.fixture
def store(empty_database):
    return PostgresOfferStore(empty_database)


@pytest.fixture
def profile(empty_database):
    return add_profile(empty_database, "Backend")


def error_code(response) -> str:
    return response.json()["error"]["code"]


def listed_ids(client, profile_id) -> list[str]:
    return [
        item["id"] for item in client.get(f"/search-profiles/{profile_id}/offers").json()["offers"]
    ]


def test_a_new_profile_lists_no_offers_and_zero_counts(new_client, profile):
    body = new_client().get(f"/search-profiles/{profile.id}/offers").json()

    assert body["offers"] == []
    assert body["counts"] == {
        "new": 0,
        "saved": 0,
        "applied": 0,
        "interview": 0,
        "offer": 0,
        "rejected": 0,
        "dismissed": 0,
    }


def test_listing_an_unknown_profile_answers_404(new_client):
    response = new_client().get(f"/search-profiles/{uuid4()}/offers")

    assert response.status_code == 404
    assert error_code(response) == "SEARCH_PROFILE_NOT_FOUND"


def test_the_list_shows_new_offers_that_passed_and_every_other_status(
    new_client, store, profile, empty_database
):
    other = add_profile(empty_database, "Data")
    passed = make_offer(title="Passed", added_at=NOW)
    failed = make_offer(title="Failed", added_at=NOW)
    applied = make_offer(title="Applied", status="applied", status_changed_at=NOW, added_at=LATER)
    only_other = make_offer(title="Only other", added_at=NOW)
    for offer in (passed, failed, applied, only_other):
        store.add(offer)
    store.add_evaluation(make_evaluation(passed.id, profile.id, notices=("Remote only",)))
    store.add_evaluation(
        make_evaluation(failed.id, profile.id, passed=False, excluded_rule="excluded_word")
    )
    store.add_evaluation(make_evaluation(only_other.id, other.id))
    client = new_client()

    body = client.get(f"/search-profiles/{profile.id}/offers").json()

    assert [item["id"] for item in body["offers"]] == [str(applied.id), str(passed.id)]
    assert body["offers"][1]["notices"] == ["Remote only"]
    assert body["offers"][0]["notices"] == []
    assert body["counts"]["new"] == 1
    assert body["counts"]["applied"] == 1
    assert sum(body["counts"].values()) == len(body["offers"])


def test_a_listed_offer_has_the_list_fields_and_no_description_or_sources(
    new_client, store, profile
):
    offer = make_offer(
        description="Long text that the list does not carry.", company="Example Labs"
    )
    store.add(offer)
    store.add_evaluation(make_evaluation(offer.id, profile.id))

    item = new_client().get(f"/search-profiles/{profile.id}/offers").json()["offers"][0]

    assert set(item) == LIST_FIELDS


def test_a_dismissed_offer_is_listed_and_can_be_undone(new_client, store, profile):
    offer = make_offer()
    store.add(offer)
    store.add_evaluation(make_evaluation(offer.id, profile.id))
    client = new_client()

    dismissed = client.post(f"/offers/{offer.id}/mark", json={"status": "dismissed"})
    after_dismiss = client.get(f"/search-profiles/{profile.id}/offers").json()

    assert dismissed.status_code == 200
    assert after_dismiss["counts"]["dismissed"] == 1
    assert after_dismiss["counts"]["new"] == 0
    assert [item["id"] for item in after_dismiss["offers"]] == [str(offer.id)]
    assert client.get(f"/offers/{offer.id}").json()["status"] == "dismissed"

    undone = client.post(f"/offers/{offer.id}/mark", json={"status": "new"})
    after_undo = client.get(f"/search-profiles/{profile.id}/offers").json()

    assert undone.json()["status"] == "new"
    assert after_undo["counts"]["new"] == 1
    assert after_undo["counts"]["dismissed"] == 0


def test_an_offer_that_failed_the_profile_is_listed_once_it_is_marked(new_client, store, profile):
    offer = make_offer()
    store.add(offer)
    store.add_evaluation(
        make_evaluation(offer.id, profile.id, passed=False, excluded_rule="excluded_word")
    )
    client = new_client()

    assert client.get(f"/search-profiles/{profile.id}/offers").json()["offers"] == []
    client.post(f"/offers/{offer.id}/mark", json={"status": "saved"})

    assert listed_ids(client, profile.id) == [str(offer.id)]


def test_an_application_moves_on_and_each_mark_is_the_one_read_back(new_client, store, profile):
    offer = make_offer(status="applied", status_changed_at=NOW)
    store.add(offer)
    client = new_client()
    dates = []

    for status in ("interview", "offer", "rejected"):
        response = client.post(f"/offers/{offer.id}/mark", json={"status": status})
        assert response.status_code == 200
        assert response.json()["status"] == status
        dates.append(response.json()["status_changed_at"])
        assert client.get(f"/offers/{offer.id}").json()["status_changed_at"] == dates[-1]

    assert len(set(dates)) == 3

    again = client.post(f"/offers/{offer.id}/mark", json={"status": "rejected"}).json()
    assert again["status_changed_at"] == dates[-1]


def test_deleting_a_profile_keeps_an_applied_offer_for_the_other_profile(
    new_client, store, profile, empty_database
):
    other = add_profile(empty_database, "Data")
    offer = make_offer(status="applied", status_changed_at=NOW)
    store.add(offer)
    store.add_evaluation(make_evaluation(offer.id, profile.id, notices=("Remote only",)))
    store.add_evaluation(make_evaluation(offer.id, other.id))
    client = new_client()

    deleted = client.delete(f"/search-profiles/{profile.id}", params={"version": 1})

    assert deleted.status_code == 204
    assert client.get(f"/search-profiles/{profile.id}/offers").status_code == 404
    assert listed_ids(client, other.id) == [str(offer.id)]
    kept = client.get(f"/offers/{offer.id}")
    assert kept.status_code == 200
    assert [item["external_id"] for item in kept.json()["sources"]] == [
        offer.sources[0].external_id
    ]


def test_a_detail_with_only_a_title_answers_null_for_what_the_source_did_not_give(
    new_client, store
):
    offer = make_offer(
        sources=(
            make_source("job-1"),
            make_source("job-2", apply_url="https://apply.example.test/2"),
        )
    )
    store.add(offer)

    body = new_client().get(f"/offers/{offer.id}").json()

    assert body["title"] == "Backend engineer"
    assert body["company"] is None
    assert body["description"] is None
    assert body["salary_min"] is None
    assert body["salary_currency"] is None
    assert body["salary_period"] is None
    assert body["seniority"] is None
    assert body["posted_on"] is None
    assert body["closes_on"] is None
    assert body["regions"] == ["europe"]
    assert body["countries"] == []
    assert [item["apply_url"] for item in body["sources"]] == [None, "https://apply.example.test/2"]


def test_marking_the_same_status_changes_nothing(new_client, store):
    offer = make_offer(status="applied", status_changed_at=NOW)
    store.add(offer)
    client = new_client()

    first = client.post(f"/offers/{offer.id}/mark", json={"status": "applied"})

    assert first.status_code == 200
    assert (
        first.json()["status_changed_at"]
        == client.get(f"/offers/{offer.id}").json()["status_changed_at"]
    )
    assert first.json()["status_changed_at"].startswith("2027-01-01")


@pytest.mark.parametrize(
    "body",
    [
        {"status": "archived"},
        {},
        {"status": "new", "extra": MARKER},
        {"status": MARKER},
    ],
    ids=["unknown status", "no status", "unknown field", "marker as status"],
)
def test_a_bad_mark_is_refused_and_repeats_nothing(new_client, store, caplog, body):
    offer = make_offer(title=MARKER, status="applied", status_changed_at=NOW)
    store.add(offer)
    client = new_client()

    response = client.post(f"/offers/{offer.id}/mark", json=body)

    assert response.status_code == 422
    assert error_code(response) == "INVALID_REQUEST"
    assert MARKER not in response.text
    assert MARKER not in caplog.text
    assert client.get(f"/offers/{offer.id}").json()["status"] == "applied"


def test_an_id_that_is_not_a_uuid_is_refused(new_client):
    response = new_client().get("/offers/not-a-uuid")

    assert response.status_code == 422
    assert error_code(response) == "INVALID_REQUEST"


def test_a_missing_offer_answers_404_to_read_and_to_mark(new_client):
    client = new_client()
    missing = uuid4()

    read = client.get(f"/offers/{missing}")
    marked = client.post(f"/offers/{missing}/mark", json={"status": "saved"})

    assert (read.status_code, error_code(read)) == (404, "OFFER_NOT_FOUND")
    assert (marked.status_code, error_code(marked)) == (404, "OFFER_NOT_FOUND")


def test_without_a_database_the_three_routes_answer_503(monkeypatch, api_engines, profile):
    monkeypatch.setattr(main, "load_database_url", lambda _root: UNREACHABLE_DATABASE)
    client = TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0])

    responses = [
        client.get(f"/search-profiles/{profile.id}/offers"),
        client.get(f"/offers/{uuid4()}"),
        client.post(f"/offers/{uuid4()}/mark", json={"status": "saved"}),
    ]

    for response in responses:
        assert response.status_code == 503
        assert error_code(response) == "DATABASE_UNAVAILABLE"


def test_no_route_creates_updates_or_deletes_an_offer(new_client, store):
    offer = make_offer()
    store.add(offer)
    client = new_client()

    answers = [
        client.put(f"/offers/{offer.id}", json={"status": "saved"}),
        client.patch(f"/offers/{offer.id}", json={"status": "saved"}),
        client.delete(f"/offers/{offer.id}"),
        client.post("/offers", json={"title": "Created"}),
    ]

    # The routes that exist refuse the methods with 405; the path without a route is 404.
    assert [response.status_code for response in answers] == [405, 405, 405, 404]
    assert client.get(f"/offers/{offer.id}").status_code == 200


def test_the_web_app_may_call_the_offer_routes_and_no_other_site_may(new_client, store, profile):
    offer = make_offer()
    store.add(offer)
    client = new_client()
    web = {"Origin": main.WEB_ORIGIN}
    foreign = {"Origin": "https://elsewhere.example.test"}

    read = client.get(f"/offers/{offer.id}", headers=web)
    preflight = client.options(
        f"/offers/{offer.id}/mark",
        headers={
            **web,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    refused = client.post(f"/offers/{offer.id}/mark", json={"status": "saved"}, headers=foreign)
    listed = client.get(f"/search-profiles/{profile.id}/offers", headers=foreign)

    assert read.headers["access-control-allow-origin"] == main.WEB_ORIGIN
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == main.WEB_ORIGIN
    assert "POST" in preflight.headers["access-control-allow-methods"]
    assert refused.status_code == 403
    assert error_code(refused) == "ORIGIN_NOT_ALLOWED"
    assert listed.status_code == 403
    assert client.get(f"/offers/{offer.id}").json()["status"] == "new"


def test_the_contract_file_lists_the_offer_routes_only():
    paths = json.loads(CONTRACT.read_text(encoding="utf-8"))["paths"]

    assert set(paths["/search-profiles/{profile_id}/offers"]) == {"get"}
    assert set(paths["/offers/{offer_id}"]) == {"get"}
    assert set(paths["/offers/{offer_id}/mark"]) == {"post"}
    assert set(paths["/offers/mark"]) == {"post"}
    assert not [
        path
        for path in paths
        if path.startswith("/offers")
        and path
        not in {
            "/offers/{offer_id}",
            "/offers/{offer_id}/mark",
            "/offers/mark",
        }
    ]


def test_a_new_offer_closed_yesterday_is_neither_listed_nor_counted(new_client, store, profile):
    today = datetime.now(UTC).date()
    yesterday = today - timedelta(days=1)
    closes_today = make_offer(title="Closes today", closes_on=today)
    closed_yesterday = make_offer(title="Closed yesterday", closes_on=yesterday)
    marked = make_offer(
        title="Marked", status="dismissed", status_changed_at=NOW, closes_on=yesterday
    )
    for offer in (closes_today, closed_yesterday, marked):
        store.add(offer)
        store.add_evaluation(make_evaluation(offer.id, profile.id))

    body = new_client().get(f"/search-profiles/{profile.id}/offers").json()

    assert {item["id"] for item in body["offers"]} == {str(closes_today.id), str(marked.id)}
    assert body["counts"]["new"] == 1
    assert body["counts"]["dismissed"] == 1


# The links of an offer: one copy per country, each with its own text (RF-01 to RF-07).

COUNTRIES = ("AT", "DE", "ES", "GB", "NL", "PL")


def _copy_text(code: str) -> str:
    return f"We hire engineers. Must be based in {code}."


def _six_links(offer_name: str = "Offer") -> tuple:
    return tuple(
        replace(
            make_source(f"{offer_name.lower()}-{code.lower()}"),
            details=CopyDetails(
                worldwide=False,
                regions=(),
                countries=(code,),
                description=_copy_text(code),
                closes_on=None,
            ),
        )
        for code in COUNTRIES
    )


def _profile_in(engine, *, work_country, countries=(), regions=("europe",), name="Copy"):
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


def _linked_offer(store, **changes):
    offer = make_offer(
        title="Backend engineer",
        company="Example Labs",
        regions=("europe",),
        countries=COUNTRIES,
        description=_copy_text("ES"),
        sources=_six_links(),
        **changes,
    )
    store.add(offer)
    return offer


def _source_codes(body) -> list[str]:
    return [item["external_id"] for item in body["sources"]]


def test_each_country_gets_its_own_link_and_the_polish_copy_comes_first(
    new_client, store, empty_database
):
    # Scenario 1: a person in Poland opens the offer.
    polish = _profile_in(empty_database, work_country="PL", name="Poland")
    offer = _linked_offer(store)

    body = new_client().get(f"/offers/{offer.id}", params={"profile_id": str(polish.id)}).json()

    assert body["sources"][0]["external_id"] == "offer-pl"
    assert body["description"] == _copy_text("PL")
    assert len(body["sources"]) == 6
    assert {tuple(item["countries"]) for item in body["sources"]} == {(code,) for code in COUNTRIES}


@pytest.mark.parametrize(
    ("work_country", "expected_first"),
    [("ES", "offer-es"), ("FR", "offer-at")],
)
def test_the_first_copy_for_the_person_and_the_rest_by_source_and_id(
    new_client, store, empty_database, work_country, expected_first
):
    # A person in Spain gets the Spanish copy; in France, none fits and the source order holds.
    profile = _profile_in(empty_database, work_country=work_country, name=work_country)
    offer = _linked_offer(store)

    body = new_client().get(f"/offers/{offer.id}", params={"profile_id": str(profile.id)}).json()

    assert body["sources"][0]["external_id"] == expected_first


def test_without_a_country_the_chosen_countries_come_first_in_their_order(
    new_client, store, empty_database
):
    # Scenario 2: no "You work from"; ES and then DE were chosen by hand.
    profile = _profile_in(
        empty_database, work_country=None, countries=("ES", "DE"), regions=(), name="Chosen"
    )
    offer = _linked_offer(store)

    body = new_client().get(f"/offers/{offer.id}", params={"profile_id": str(profile.id)}).json()

    assert _source_codes(body)[:2] == ["offer-es", "offer-de"]


def test_a_worldwide_copy_and_a_closed_copy_are_ordered_last_and_after(
    new_client, store, empty_database
):
    # Scenario 3: the open PL copy, then the worldwide copy, then the closed PL copy.
    profile = _profile_in(empty_database, work_country="PL", name="Closed")
    closed = replace(
        make_source("offer-closed"),
        details=CopyDetails(False, (), ("PL",), _copy_text("PL"), date(2026, 12, 31)),
    )
    worldwide = replace(
        make_source("offer-worldwide"),
        details=CopyDetails(True, (), (), "Worldwide copy.", None),
    )
    polish = replace(
        make_source("offer-polish"),
        details=CopyDetails(False, (), ("PL",), _copy_text("PL"), None),
    )
    offer = make_offer(
        title="Backend engineer",
        company="Example Labs",
        countries=("PL",),
        sources=(closed, worldwide, polish),
    )
    store.add(offer)

    body = new_client().get(f"/offers/{offer.id}", params={"profile_id": str(profile.id)}).json()

    assert _source_codes(body) == ["offer-polish", "offer-worldwide", "offer-closed"]


def test_an_unknown_link_has_null_places_and_no_closing_date(new_client, store, empty_database):
    profile = _profile_in(empty_database, work_country="PL", name="Unknown")
    known = replace(
        make_source("offer-known"),
        details=CopyDetails(False, (), ("PL",), _copy_text("PL"), None),
    )
    unknown = make_source("offer-unknown")
    offer = make_offer(title="Backend engineer", company="Example Labs", sources=(unknown, known))
    store.add(offer)

    body = new_client().get(f"/offers/{offer.id}", params={"profile_id": str(profile.id)}).json()
    by_code = {item["external_id"]: item for item in body["sources"]}

    assert body["sources"][-1]["external_id"] == "offer-unknown"
    assert by_code["offer-unknown"]["worldwide"] is None
    assert by_code["offer-unknown"]["regions"] == []
    assert by_code["offer-unknown"]["countries"] == []
    assert by_code["offer-unknown"]["closes_on"] is None


def test_without_profile_id_the_answer_is_as_before(new_client, store, empty_database):
    offer = _linked_offer(store)

    body = new_client().get(f"/offers/{offer.id}").json()

    assert body["description"] == _copy_text("ES")
    assert _source_codes(body) == sorted(_source_codes(body))


def test_an_unknown_profile_in_the_link_request_answers_not_found(new_client, store):
    offer = _linked_offer(store)

    response = new_client().get(f"/offers/{offer.id}", params={"profile_id": str(uuid4())})

    assert response.status_code == 404
    assert error_code(response) == "SEARCH_PROFILE_NOT_FOUND"


def test_a_link_of_another_offer_is_not_moved_by_a_later_offer(store):
    # CB-02: a link saved for one offer is not written from another offer.
    first = make_offer(title="First", company="Example Labs", sources=(make_source("shared"),))
    second = make_offer(title="Second", company="Example Labs", sources=(make_source("other"),))
    store.add(first)
    store.add(second)
    claimed = replace(
        make_source("shared"),
        details=CopyDetails(False, (), ("PL",), "Must be based in Poland.", None),
    )

    with store.open_batch() as writer:
        writer.save_joined(replace(second, sources=(claimed,)))

    assert [source.external_id for source in store.load(first.id).sources] == ["shared"]
    assert store.load(first.id).sources[0].details is None
    assert [source.external_id for source in store.load(second.id).sources] == ["other"]


# Groups of the new ads of one job, and the marks of several offers (RF-18 to RF-22).

JOB_TEXT = " ".join(f"skill{number}" for number in range(100))


def _job_text(changes: int, marker: str = "variant") -> str:
    words = JOB_TEXT.split()
    for index in range(changes):
        words[index] = f"{marker}{index}"
    return " ".join(words)


def _city_ad(store, profile, number: int, *, title: str, text: str, status: str = "new"):
    offer = make_offer(
        title=title,
        company="Example Labs",
        description=text,
        countries=("PL",),
        regions=("europe",),
        status=status,
        added_at=NOW + timedelta(minutes=number),
        sources=(make_source(f"ad-{title}-{number}"),),
    )
    store.add(offer)
    store.add_evaluation(make_evaluation(offer.id, profile.id))
    return offer


def _rows(client, profile_id) -> list[dict]:
    return client.get(f"/search-profiles/{profile_id}/offers").json()["offers"]


def test_many_cities_are_one_row_counted_once(new_client, store, empty_database):
    # Scenario 9: 53 ads of one job for 53 places, with small differences in the texts.
    profile = _profile_in(empty_database, work_country="PL", name="Groups")
    for number in range(53):
        _city_ad(
            store,
            profile,
            number,
            title=f"Software Engineer, AI Data - Town{number:02d}, Poland",
            text=_job_text(number % 4, marker=f"v{number % 4}"),
        )

    body = new_client().get(f"/search-profiles/{profile.id}/offers").json()

    assert len(body["offers"]) == 1
    assert body["counts"]["new"] == 1
    group = body["offers"][0]["group"]
    assert group["ad_count"] == 53
    assert group["more_ads"] == 52
    assert group["title"] == "Software Engineer, AI Data"
    assert len(group["ads"]) == 53
    assert group["notices"] == []


def test_different_texts_are_two_groups_and_dismissing_one_leaves_the_other(
    new_client, store, empty_database
):
    # Scenario 16: "Payments" and "Warsaw" with the same shape of title and other texts.
    profile = _profile_in(empty_database, work_country="PL", name="Two")
    payments = [
        _city_ad(store, profile, number, title="Engineer - Payments, Poland", text=JOB_TEXT)
        for number in range(2)
    ]
    warsaw = [
        _city_ad(
            store,
            profile,
            number + 10,
            title="Engineer - Warsaw, Poland",
            text="A different job with other words entirely. " * 20,
        )
        for number in range(2)
    ]
    client = new_client()

    rows = _rows(client, profile.id)
    assert sorted(row["group"]["place"] for row in rows) == ["Payments, Poland", "Warsaw, Poland"]

    dismissed = client.post(
        "/offers/mark",
        json={"offer_ids": [str(offer.id) for offer in payments], "status": "dismissed"},
    )
    assert dismissed.status_code == 200
    assert len(dismissed.json()["changed_ids"]) == 2

    after = _rows(client, profile.id)
    assert [row["group"]["place"] for row in after if row["status"] == "new"] == ["Warsaw, Poland"]
    assert {row["status"] for row in after if row["status"] != "new"} == {"dismissed"}
    [remaining] = [row for row in after if row["status"] == "new"]
    assert sorted(ad["id"] for ad in remaining["group"]["ads"]) == sorted(
        str(offer.id) for offer in warsaw
    )


def test_dismiss_a_group_and_undo_it_keeps_a_mark_made_meanwhile(new_client, store, empty_database):
    # Scenario 12: three new ads; one is applied before the request arrives.
    profile = _profile_in(empty_database, work_country="PL", name="Undo")
    ads = [
        _city_ad(store, profile, number, title=f"Engineer - Town{number}, Poland", text=JOB_TEXT)
        for number in range(3)
    ]
    client = new_client()
    applied = client.post(f"/offers/{ads[0].id}/mark", json={"status": "applied"})
    assert applied.status_code == 200

    dismissed = client.post(
        "/offers/mark",
        json={"offer_ids": [str(offer.id) for offer in ads], "status": "dismissed"},
    )
    assert len(dismissed.json()["changed_ids"]) == 2
    assert client.get(f"/offers/{ads[0].id}").json()["status"] == "applied"

    restored = client.post(
        "/offers/mark",
        json={"offer_ids": [str(offer.id) for offer in ads], "status": "new"},
    )

    assert sorted(restored.json()["changed_ids"]) == sorted(str(o.id) for o in ads[1:])
    assert client.get(f"/offers/{ads[0].id}").json()["status"] == "applied"
    assert client.get(f"/offers/{ads[1].id}").json()["status"] == "new"


def test_a_mark_of_several_offers_changes_only_those_in_the_expected_status(
    new_client, store, empty_database
):
    profile = _profile_in(empty_database, work_country="PL", name="Batch")
    new_one = _city_ad(store, profile, 1, title="Engineer - Town1, Poland", text=JOB_TEXT)
    saved = _city_ad(
        store, profile, 2, title="Engineer - Town2, Poland", text=JOB_TEXT, status="saved"
    )
    client = new_client()
    unknown = uuid4()

    body = client.post(
        "/offers/mark",
        json={
            "offer_ids": [str(new_one.id), str(saved.id), str(unknown)],
            "status": "dismissed",
        },
    ).json()

    assert body["changed_ids"] == [str(new_one.id)]
    assert client.get(f"/offers/{saved.id}").json()["status"] == "saved"


@pytest.mark.parametrize(
    "body",
    [
        {"offer_ids": [], "status": "dismissed"},
        {"offer_ids": [str(uuid4())] * 501, "status": "dismissed"},
        {"offer_ids": [str(uuid4())], "status": "applied"},
    ],
)
def test_a_bad_bulk_mark_is_refused_and_changes_nothing(new_client, body):
    response = new_client().post("/offers/mark", json=body)

    assert response.status_code == 422
