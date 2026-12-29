"""Lectura y comparación de fechas, con o sin zona horaria."""

from datetime import datetime


def parse_moment(text: object) -> datetime | None:
    """Fecha ISO a `datetime`; `None` si no es texto o no se puede leer."""
    if not isinstance(text, str):
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def is_before(moment: datetime, cutoff: datetime) -> bool:
    """`moment < cutoff`. Un `moment` sin zona se toma como hora local (`astimezone()`)."""
    if moment.tzinfo is None:
        moment = moment.astimezone()
    if cutoff.tzinfo is None:
        cutoff = cutoff.astimezone()
    return moment < cutoff
