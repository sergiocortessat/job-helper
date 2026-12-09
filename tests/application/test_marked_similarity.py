from job_helper.application.marked_similarity import (
    MARKED_STATES,
    MAX_SIMILAR,
    SIMILARITY_THRESHOLD,
    similar_marked_offers,
)
from job_helper.application.offer_results import RelatedOffer
from job_helper.domain.models import JobPosting

BASE = {
    "job_id": "1",
    "title": "Backend Python",
    "company": "Nubes Ficticias de Valencia S.L.",
    "location": "Valencia, Comunidad Valenciana, España",
    "workplace": "hybrid",
    "is_repost": False,
    "url": "https://example.com/jobs/1",
}


def posting(**changes) -> JobPosting:
    return JobPosting(**{**BASE, **changes})


class FakeMemory:
    def __init__(self, found):
        self.found = found
        self.calls = []

    def similar(self, posting, *, states, limit, threshold):
        self.calls.append((posting.job_id, tuple(states), limit, threshold))
        return list(self.found)

    def similar_to(self, job_id, *, limit):
        return None


def _similar(job_id, score, state="applied"):
    return RelatedOffer(job_id, f"T{job_id}", "Acme", state, score)


def test_similar_marked_offers_threshold_is_inclusive():
    memory = FakeMemory([_similar("a", 0.8), _similar("b", 0.79)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["a"]


def test_similar_marked_offers_sorts_most_similar_first():
    memory = FakeMemory([_similar("a", 0.81), _similar("b", 0.95, "rejected"), _similar("c", 0.9)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["b", "c", "a"]


def test_similar_marked_offers_keeps_at_most_max_similar():
    memory = FakeMemory([_similar(job_id, 0.8 + i / 100) for i, job_id in enumerate("abcde")])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["e", "d", "c"]


def test_similar_marked_offers_excludes_own_offer():
    memory = FakeMemory([_similar("a", 0.85), _similar("1", 0.99), _similar("b", 0.9)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["b", "a"]


def test_similar_marked_offers_keeps_only_marked_states():
    memory = FakeMemory(
        [
            _similar("a", 0.9, "seen"),
            _similar("b", 0.9, "discarded"),
            _similar("c", 0.9, "scored"),
            _similar("d", 0.9, "applied"),
        ]
    )

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["d"]


def test_similar_marked_offers_passes_threshold_to_memory():
    memory = FakeMemory([])

    similar_marked_offers(posting(), memory)

    assert [call[3] for call in memory.calls] == [0.8]


def test_similar_marked_offers_asks_memory_with_marked_states_limit_and_threshold():
    memory = FakeMemory([])

    similar_marked_offers(posting(), memory)

    assert memory.calls == [("1", ("applied", "rejected"), MAX_SIMILAR + 1, SIMILARITY_THRESHOLD)]


def test_similar_marked_offers_keeps_search_order_on_ties():
    memory = FakeMemory([_similar("b", 0.9), _similar("a", 0.9), _similar("c", 0.9)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["b", "a", "c"]


def test_marked_states_are_applied_and_rejected():
    assert MARKED_STATES == ("applied", "rejected")
    assert (SIMILARITY_THRESHOLD, MAX_SIMILAR) == (0.8, 3)


def test_similar_marked_offers_without_matches_is_empty():
    assert similar_marked_offers(posting(), FakeMemory([])) == ()
