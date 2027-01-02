"""Takes the place out of a title such as "Backend developer - Madrid, Spain"."""

import re

from job_helper.domain.place_names import COUNTRY_NAMES, SPANISH_COUNTRY_NAMES
from job_helper.shared.text import normalize

_FINAL_BRACKETS = re.compile(r"(?P<rest>.*)[(\[](?P<part>[^()\[\]]*)[)\]]\s*")
# The last of these is the one that counts: the greedy `.*` takes the others.
_DASH_OR_PIPE = re.compile(r"(?P<rest>.*) [-–|] (?P<part>.*)")
# "City, Country" or "City, Area, Country".
_MAX_PARTS = 3


def split_place(title: str) -> tuple[str, str] | None:
    """The title without its place, and the place as it is written.

    The place is the text in brackets at the end or, without them, after the last dash or
    pipe: a country, or up to three parts with commas that end in one. Without brackets,
    dashes or pipes, it is only a country after the last comma.

    Return `None` when that part is not a place, or when nothing else is left.
    """
    match = _FINAL_BRACKETS.fullmatch(title) or _DASH_OR_PIPE.fullmatch(title)
    if match is not None:
        rest, place = match["rest"], match["part"]
        parts = place.split(",")
        is_place = (
            len(parts) <= _MAX_PARTS
            and all(part.strip() for part in parts)
            and _is_country(parts[-1])
        )
    else:
        rest, _, place = title.rpartition(",")
        is_place = _is_country(place)

    rest, place = rest.strip(), place.strip()
    if not is_place or not rest:
        return None
    return rest, place


def _country_key(name: str) -> str:
    return " ".join(normalize(name).split())


_COUNTRIES = frozenset(
    _country_key(name)
    for names_by_code in (COUNTRY_NAMES, SPANISH_COUNTRY_NAMES)
    for names in names_by_code.values()
    for name in names
)


def _is_country(text: str) -> bool:
    return _country_key(text) in _COUNTRIES
