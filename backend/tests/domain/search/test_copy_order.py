"""The copies of one offer: which one the profile sees first (RF-04 and RF-06)."""

from dataclasses import replace
from datetime import timedelta

from search_builders import EUROPE, TODAY, make_found, make_profile, make_saved, make_source

from job_helper.domain.offers.offer import CopyDetails, OfferSource
from job_helper.domain.search.evaluation import evaluate_saved_offer, rank_copies

BASE = "Backend Developer at Example Labs. Build the example APIs in Python."


def _copy(
    external_id: str,
    *,
    countries: tuple[str, ...] = (),
    worldwide: bool = False,
    text: str | None = BASE,
    closes_on=None,
    details: bool = True,
) -> OfferSource:
    source = make_source(source="example-board", external_id=external_id)
    if not details:
        return source
    return replace(
        source,
        details=CopyDetails(
            worldwide=worldwide,
            regions=(),
            countries=countries,
            description=text,
            closes_on=closes_on,
        ),
    )


def _offer(*sources: OfferSource, **changes):
    found = make_found(description=BASE, closes_on=None)
    return make_saved(found, sources=sources, **changes)


def _order(ranked) -> list[str]:
    return [source.external_id for source, _ in ranked]


def test_open_copy_before_worldwide_and_closed() -> None:
    # Scenario 3: a worldwide copy, an open PL copy and a closed PL copy.
    profile = make_profile(work_country="PL", areas=EUROPE)
    closed = _copy("closed", countries=("PL",), closes_on=TODAY - timedelta(days=1))
    worldwide = _copy("worldwide", worldwide=True)
    polish = _copy("polish", countries=("PL",))

    ranked = rank_copies(_offer(closed, worldwide, polish), profile, today=TODAY)

    assert _order(ranked) == ["polish", "worldwide", "closed"]


def test_the_first_copy_gives_the_verdict() -> None:
    profile = make_profile(work_country="PL", areas=EUROPE)
    polish = _copy("polish", countries=("PL",), text="Must be based in Poland.")
    german = _copy("german", countries=("DE",), text="Must be based in Germany.")

    verdict = evaluate_saved_offer(_offer(german, polish), profile, today=TODAY)

    assert verdict.passed


def test_an_open_failing_copy_is_not_saved_by_a_closed_passing_one() -> None:
    # RF-04: only open copies count while one of them is open.
    profile = make_profile(work_country="PL", areas=EUROPE)
    open_german = _copy("open", countries=("DE",), text="Must be based in Germany.")
    closed_polish = _copy("closed", countries=("PL",), closes_on=TODAY - timedelta(days=1))

    verdict = evaluate_saved_offer(_offer(open_german, closed_polish), profile, today=TODAY)

    assert verdict.passed is False
    assert verdict.excluded_rule == "hiring_excludes_country"


def test_a_known_link_comes_before_an_unknown_one_with_the_same_fit() -> None:
    profile = make_profile(work_country="PL", areas=EUROPE)
    unknown = _copy("a-unknown", details=False)
    known = _copy("b-known", countries=("PL",))

    assert _order(rank_copies(_offer(unknown, known), profile, today=TODAY)) == [
        "b-known",
        "a-unknown",
    ]


def test_ties_are_ordered_by_source_and_then_id() -> None:
    profile = make_profile(work_country="PL", areas=EUROPE)
    second = _copy("2", countries=("PL",))
    first = _copy("1", countries=("PL",))

    assert _order(rank_copies(_offer(second, first), profile, today=TODAY)) == ["1", "2"]
