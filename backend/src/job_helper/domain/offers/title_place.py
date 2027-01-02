"""Takes the place out of a title such as "Backend developer - Madrid, Spain"."""

import re

from job_helper.domain.place_names import COUNTRY_NAMES, SPANISH_COUNTRY_NAMES
from job_helper.shared.text import normalize

_FINAL_BRACKETS = re.compile(r"(?P<rest>.*)[(\[](?P<part>[^()\[\]]*)[)\]]\s*")
# The last of these is the one that counts: the greedy `.*` takes the others.
_DASH_OR_PIPE = re.compile(r"(?P<rest>.*) [-–|] (?P<part>.*)")
# "City, Country" or "City, Area, Country".
_MAX_PARTS = 3
# Parts that say how the job is done and not where, written without spaces or hyphens.
_NOT_PLACES = frozenset(
    ("remote hybrid onsite hourly fulltime parttime contract freelance permanent temporary").split()
)


def split_place(title: str) -> tuple[str, str] | None:
    """The title without its place, and the place as it is written.

    The place is the text in brackets at the end or, without them, after the last dash or
    pipe: a country, or up to three parts with commas that end in one. Without brackets,
    dashes or pipes, it is only a country after the last comma. The parts that are not a
    place, such as "Remote", are left out of the place that is returned.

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
    return rest, _without_not_places(place)


def has_city(place: str) -> bool:
    """Say whether a place of `split_place` has a part before its country."""
    return "," in place


def _without_not_places(place: str) -> str:
    """The place without the parts that are not one. Its country always stays."""
    parts = [part.strip() for part in place.split(",")]
    return ", ".join(part for part in parts if not _is_not_place(part))


def _is_not_place(part: str) -> bool:
    return normalize(part).replace("-", "").replace(" ", "") in _NOT_PLACES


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
