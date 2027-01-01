"""The location rule: remote and in-person offers, with or without the person's country."""

import pytest
from search_builders import EUROPE, WORLDWIDE, make_areas, make_found

from job_helper.domain.search.location import check_location
from job_helper.domain.search.verdict import Verdict

GERMANY_ONLY = make_areas(worldwide=False, regions=(), countries=("DE",))
MUST_BE_IN_GERMANY = "Must be based in Germany."


def located(offer, *, work_country: str | None = None, areas=EUROPE) -> Verdict:
    return check_location(offer, work_country=work_country, areas=areas)


def test_working_from_a_country() -> None:
    # Scenario 3: "You work from" is Poland.
    no_places = make_found(countries=())
    poland = make_found(countries=("PL",))
    europe = make_found(regions=("europe",))
    germany = make_found(countries=("DE",))

    assert located(no_places, work_country="PL") == Verdict()
    assert located(poland, work_country="PL") == Verdict()
    assert located(europe, work_country="PL") == Verdict()
    assert located(germany, work_country="PL") == Verdict(notices=("location_check_hiring",))


def test_places_include_the_country_with_a_clear_no_stay_with_a_notice() -> None:
    # Scenario 7: the offer is for Europe and the text says "must be based in Germany".
    offer = make_found(regions=("europe",), description=MUST_BE_IN_GERMANY)

    assert located(offer, work_country="PL") == Verdict(notices=("location_text_restricts",))


def test_a_clear_no_with_places_elsewhere_leaves_out() -> None:
    # Scenario 4: the person works from Poland, the offer is for Germany and the text says no.
    offer = make_found(countries=("DE",), description=MUST_BE_IN_GERMANY)

    assert located(offer, work_country="PL") == Verdict(excluded_rule="hiring_excludes_country")


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 5: the same offer, with texts that do not clearly say no.
        "Right to work in Germany.",
        "You do not need to be based in Germany.",
        "Must be based in Berlin.",
        "Must be based in Germany or Poland.",
        "Must be based in Germany or nearby.",
        "Our Cyprus office location only.",
        "Ideally you must be based in Germany.",
    ],
)
def test_not_a_clear_no_stays_with_check_hiring(description: str) -> None:
    offer = make_found(countries=("DE",), description=description)

    assert located(offer, work_country="PL") == Verdict(notices=("location_check_hiring",))


def test_eu_only_for_a_person_from_poland_stays() -> None:
    # Scenario 6: an offer for Germany says "EU only" and the person works from Poland.
    offer = make_found(countries=("DE",), description="EU only.")

    assert located(offer, work_country="PL") == Verdict(notices=("location_check_hiring",))


def test_a_remote_offer_open_to_the_world_with_a_clear_no_stays() -> None:
    offer = make_found(worldwide=True, description=MUST_BE_IN_GERMANY)

    assert located(offer, work_country="PL") == Verdict(notices=("location_text_restricts",))


def test_a_remote_offer_without_places_with_a_clear_no_stays() -> None:
    offer = make_found(countries=(), description=MUST_BE_IN_GERMANY)

    assert located(offer, work_country="PL") == Verdict(notices=("location_text_restricts",))


def test_without_a_country_the_offer_must_be_in_the_search_area() -> None:
    # Scenario 8: no "You work from" country, the search is Europe.
    outside = make_found(countries=("US",))
    no_places = make_found(countries=())

    assert located(outside, work_country=None) == Verdict(excluded_rule="outside_search_areas")
    assert located(no_places, work_country=None) == Verdict()


def test_without_a_country_a_place_in_the_search_area_stays() -> None:
    offer = make_found(countries=("DE",))

    assert located(offer, work_country=None, areas=GERMANY_ONLY) == Verdict()
    assert located(offer, work_country=None, areas=EUROPE) == Verdict()


def test_a_region_includes_every_country_of_it() -> None:
    assert located(make_found(regions=("europe",)), areas=GERMANY_ONLY) == Verdict()
    assert located(make_found(countries=("CY",)), areas=EUROPE) == Verdict()


def test_a_worldwide_search_takes_every_remote_offer() -> None:
    offer = make_found(countries=("US",))

    assert located(offer, work_country=None, areas=WORLDWIDE) == Verdict()


def test_a_hybrid_offer_is_decided_only_by_the_search_area() -> None:
    # Scenario 9: the person works from Poland; the offers are hybrid.
    outside = make_found(workplace="hybrid", countries=("US",))
    no_places = make_found(workplace="hybrid", countries=())
    inside = make_found(workplace="on_site", countries=("DE",))

    assert located(outside, work_country="PL") == Verdict(excluded_rule="outside_search_areas")
    assert located(no_places, work_country="PL") == Verdict(notices=("location_unknown",))
    assert located(inside, work_country="PL") == Verdict()


def test_a_hybrid_offer_ignores_the_text() -> None:
    offer = make_found(workplace="hybrid", countries=("DE",), description=MUST_BE_IN_GERMANY)

    assert located(offer, work_country="PL") == Verdict()


def test_a_worldwide_search_includes_every_in_person_offer() -> None:
    offer = make_found(workplace="on_site", countries=("US",))

    assert located(offer, work_country="PL", areas=WORLDWIDE) == Verdict()


def test_an_unknown_workplace_is_treated_as_remote() -> None:
    offer = make_found(workplace=None, countries=("US",))

    assert located(offer, work_country=None) == Verdict(excluded_rule="outside_search_areas")
    assert located(make_found(workplace=None, countries=("DE",)), work_country="PL") == Verdict(
        notices=("location_check_hiring",)
    )


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 20: the "only" forms about where the job is leave the offer out.
        "Location: Germany only.",
        "Remote (Germany only)",
        "This is a fully remote role, Germany only.",
        "Open to Germany only.",
        "Open to residents of Germany only.",
        "Ubicación: solo España",
        # RF-12: a word about the job ("hiring") next to the "only" form.
        "Hiring in Germany only.",
    ],
)
def test_only_form_about_the_location_leaves_out_the_offer_for_germany(description: str) -> None:
    offer = make_found(countries=("DE",), description=description)

    assert located(offer, work_country="PL") == Verdict(excluded_rule="hiring_excludes_country")


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 20: the "only" forms about other topics stay with a notice.
        "Salary range: Germany only.",
        "Salary band for Germany only",
        "Holidays: Germany only.",
        "Parental leave (Germany only)",
        "Parental leave for residents of Germany only",
        "Equity: US only.",
        "Relocation to Germany only.",
        # Scenario 20 and RF-12: "we" is not a word about the job, and a sentence of small
        # words alone is not a clear no.
        "We work in Germany only.",
        "We are hiring in Germany only.",
        "Sólo España.",
        "For Germany only.",
    ],
)
def test_only_form_about_another_topic_stays_with_a_notice(description: str) -> None:
    offer = make_found(countries=("DE",), description=description)

    assert located(offer, work_country="PL") == Verdict(notices=("location_check_hiring",))


def test_only_form_in_the_title_leaves_out_the_offer() -> None:
    # Scenario 20: the title "Developer (US only)" leaves the offer out.
    offer = make_found(countries=("DE",), title="Developer (US only)")

    assert located(offer, work_country="PL") == Verdict(excluded_rule="hiring_excludes_country")


@pytest.mark.parametrize("work_country", [None, "PL"])
@pytest.mark.parametrize("workplace", ["hybrid", "on_site"])
def test_in_person_without_places_in_a_worldwide_search(
    workplace: str, work_country: str | None
) -> None:
    # Scenario 21 and RF-09: the search is the whole world, the offer has no places, so it stays
    # with a notice, with or without a country for the person.
    offer = make_found(workplace=workplace, countries=())

    assert located(offer, work_country=work_country, areas=WORLDWIDE) == Verdict(
        notices=("location_unknown",)
    )


@pytest.mark.parametrize("workplace", ["hybrid", "on_site"])
def test_in_person_without_places_in_a_worldwide_search_ignores_the_text(workplace: str) -> None:
    # RF-09: the text does not decide an in-person offer, even with a worldwide search.
    offer = make_found(workplace=workplace, countries=(), description=MUST_BE_IN_GERMANY)

    assert located(offer, work_country="PL", areas=WORLDWIDE) == Verdict(
        notices=("location_unknown",)
    )


@pytest.mark.parametrize("workplace", ["hybrid", "on_site"])
def test_in_person_with_places_in_a_worldwide_search_stays(workplace: str) -> None:
    # RF-09: a worldwide search includes every place, also a country that is not the person's.
    offer = make_found(workplace=workplace, countries=("US",))

    assert located(offer, work_country="PL", areas=WORLDWIDE) == Verdict()
