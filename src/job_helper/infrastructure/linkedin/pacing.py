"""Ritmo humano de las acciones: escritura letra a letra y pausas."""

from collections.abc import Callable
from typing import Protocol

from job_helper.domain.criteria import Pacing


class RandomLike(Protocol):
    """Fuente de azar con `uniform`; la cumple `random.Random`."""

    def uniform(self, a: float, b: float) -> float: ...


class Typeable(Protocol):
    """Elemento de la página en el que se escribe carácter a carácter."""

    def press_sequentially(self, text: str) -> None: ...


class HumanPacer:
    """Escribe y espera con los tiempos de `Pacing`; azar y espera entran por parámetro."""

    def __init__(self, pacing: Pacing, rng: RandomLike, sleep: Callable[[float], None]) -> None:
        self._pacing = pacing
        self._rng = rng
        self._sleep = sleep
        self._opens = 0

    def type_text(self, locator: Typeable, text: str) -> None:
        """Escribe `text` carácter a carácter con una pausa aleatoria entre ellos."""
        low = self._pacing.typing_ms_per_char.min
        high = self._pacing.typing_ms_per_char.max
        for char in text:
            locator.press_sequentially(char)
            self._sleep(self._rng.uniform(low, high) / 1000)

    def pause(self) -> None:
        """Espera entre acciones."""
        self._sleep(
            self._rng.uniform(
                self._pacing.between_actions_s.min, self._pacing.between_actions_s.max
            )
        )

    def after_open(self) -> None:
        """Cuenta una oferta abierta y hace la pausa larga cada `every_n_opens`."""
        self._opens += 1
        if self._opens % self._pacing.long_pause.every_n_opens == 0:
            seconds = self._pacing.long_pause.seconds
            self._sleep(self._rng.uniform(seconds.min, seconds.max))
