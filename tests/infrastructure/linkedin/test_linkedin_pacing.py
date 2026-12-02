"""Tests de `infrastructure/linkedin/pacing.py` con azar y espera falsos."""

from job_helper.domain.criteria import IntRange, LongPause, Pacing
from job_helper.infrastructure.linkedin.pacing import HumanPacer


class FakeRng:
    """Registra los rangos pedidos y devuelve siempre el extremo alto."""

    def __init__(self) -> None:
        self.calls: list[tuple[float, float]] = []

    def uniform(self, a: float, b: float) -> float:
        self.calls.append((a, b))
        return b


class FakeLocator:
    def __init__(self, events: list[tuple[str, object]]) -> None:
        self._events = events

    def press_sequentially(self, text: str) -> None:
        self._events.append(("press", text))


def _pacing(every_n: int = 3) -> Pacing:
    return Pacing(
        typing_ms_per_char=IntRange(min=50, max=150),
        between_actions_s=IntRange(min=2, max=5),
        long_pause=LongPause(every_n_opens=every_n, seconds=IntRange(min=30, max=60)),
    )


def test_type_text_char_by_char() -> None:
    events: list[tuple[str, object]] = []
    rng = FakeRng()
    pacer = HumanPacer(_pacing(), rng, lambda s: events.append(("sleep", s)))

    pacer.type_text(FakeLocator(events), "abc")

    assert events == [
        ("press", "a"),
        ("sleep", 0.15),
        ("press", "b"),
        ("sleep", 0.15),
        ("press", "c"),
        ("sleep", 0.15),
    ]
    assert rng.calls == [(50, 150)] * 3


def test_pause_and_long_pause() -> None:
    sleeps: list[float] = []
    rng = FakeRng()
    pacer = HumanPacer(_pacing(every_n=3), rng, sleeps.append)

    pacer.pause()
    pacer.pause()
    assert rng.calls == [(2, 5), (2, 5)]
    assert sleeps == [5, 5]

    sleeps.clear()
    rng.calls.clear()
    for _ in range(7):
        pacer.after_open()

    # Pausa larga solo en las aperturas 3 y 6, dentro de long_pause.seconds.
    assert rng.calls == [(30, 60), (30, 60)]
    assert len(sleeps) == 2
    assert all(30 <= s <= 60 for s in sleeps)


def test_no_long_pause_before_nth_open() -> None:
    sleeps: list[float] = []
    pacer = HumanPacer(_pacing(every_n=3), FakeRng(), sleeps.append)

    pacer.after_open()
    pacer.after_open()

    assert sleeps == []
