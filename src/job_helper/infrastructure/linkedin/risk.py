"""Detección de señales de riesgo en una página de LinkedIn. Función pura, sin Playwright."""

from typing import Literal
from urllib.parse import urlsplit

RiskSignal = Literal[
    "checkpoint", "captcha", "security_verification", "unusual_activity", "restricted"
]

_URL_SIGNALS: tuple[tuple[str, RiskSignal], ...] = (("/checkpoint", "checkpoint"),)
_TITLE_SIGNALS: tuple[tuple[str, RiskSignal], ...] = (
    ("captcha", "captcha"),
    ("security verification", "security_verification"),
    ("unusual activity", "unusual_activity"),
    ("restricted", "restricted"),
)


def detect_risk(url: str, title: str) -> RiskSignal | None:
    """Señal de riesgo de una página, o `None`.

    La ruta de la URL gana al título; entre las del título, la primera de la lista.
    La query no cuenta. El login y el authwall no son señales de riesgo.
    """
    path = urlsplit(url).path
    for fragment, signal in _URL_SIGNALS:
        if fragment in path:
            return signal
    lowered = title.lower()
    for fragment, signal in _TITLE_SIGNALS:
        if fragment in lowered:
            return signal
    return None
