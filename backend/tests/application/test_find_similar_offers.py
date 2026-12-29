import pytest

from job_helper.application.find_similar_offers import find_similar_offers
from job_helper.application.marked_similarity import SIMILARITY_THRESHOLD
from job_helper.application.offer_results import RelatedOffer
from job_helper.domain.models import OfferState
from job_helper.shared.errors import SemanticMemoryError


class _NullMemory:
    """Memoria falsa mínima: no guarda nada."""

    def add(self, posting, state, saved_at) -> None:
        pass

    def similar(self, posting, *, states, limit: int, threshold: float) -> list[RelatedOffer]:
        return []

    def similar_to(self, job_id: str, *, limit: int) -> list[RelatedOffer] | None:
        return None

    def set_state(self, job_id: str, state: OfferState) -> bool:
        return True

    def remove(self, job_id: str) -> bool:
        return True

    def close(self) -> None:
        pass


class _SimilarToMemory(_NullMemory):
    """Memoria falsa que devuelve una respuesta fija a `similar_to` y registra la llamada."""

    def __init__(self, related=None, fail=False):
        self.related = related
        self.fail = fail
        self.calls: list[tuple[str, int]] = []

    def similar_to(self, job_id, *, limit):
        self.calls.append((job_id, limit))
        if self.fail:
            raise SemanticMemoryError("caída")
        return self.related


def test_find_similar_offers_returns_offers_and_threshold():
    related = [
        RelatedOffer("2", "Dos", "Beta", "applied", 0.5),
        RelatedOffer("3", "Tres", "Beta", "rejected", 0.4),
    ]
    memory = _SimilarToMemory(related)
    result = find_similar_offers(memory, "1", limit=5)

    assert result.job_id == "1"
    assert result.offers == tuple(related)
    assert result.threshold == SIMILARITY_THRESHOLD
    assert memory.calls == [("1", 5)]


def test_find_similar_offers_missing_offer():
    result = find_similar_offers(_SimilarToMemory(None), "7", limit=3)

    assert result.offers is None


def test_find_similar_offers_alone_gives_empty_tuple():
    result = find_similar_offers(_SimilarToMemory([]), "7", limit=3)

    assert result.offers == ()


def test_find_similar_offers_does_not_catch_memory_errors():
    with pytest.raises(SemanticMemoryError):
        find_similar_offers(_SimilarToMemory(fail=True), "1", limit=3)
