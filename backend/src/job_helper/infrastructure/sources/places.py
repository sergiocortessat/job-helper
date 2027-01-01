"""Turns the place names of a source into region and country codes."""

from collections.abc import Iterable
from dataclasses import dataclass

from job_helper.domain.place_names import COUNTRY_NAMES, REGION_NAMES
from job_helper.infrastructure.sources.offer_fields import one_line
from job_helper.shared.text import normalize

_MAX_UNKNOWN_LENGTH = 100


@dataclass(frozen=True)
class Places:
    """Where an offer is open. With `worldwide`, there are no regions or countries."""

    worldwide: bool
    regions: tuple[str, ...]
    countries: tuple[str, ...]
    unknown: tuple[str, ...]


def _key(name: str) -> str:
    """The same name written in another way gives the same key."""
    return " ".join(normalize(name).replace("\u2019", "'").replace("&", "and").split())


_CODE_BY_NAME = {_key(name): code for code, names in COUNTRY_NAMES.items() for name in names}
_REGIONS_BY_NAME = {_key(name): regions for name, regions in REGION_NAMES.items()}
_WORLDWIDE_NAMES = frozenset(("anywhere", "worldwide"))


def read_places(names: Iterable[str]) -> Places:
    """Read the place names. No names, or only unknown ones, are not the whole world."""
    worldwide = False
    regions: set[str] = set()
    countries: set[str] = set()
    unknown: list[str] = []
    for name in names:
        text = one_line(name)
        if text is None:
            continue
        key = _key(text)
        if key in _WORLDWIDE_NAMES:
            worldwide = True
        elif key in _REGIONS_BY_NAME:
            regions.update(_REGIONS_BY_NAME[key])
        elif key in _CODE_BY_NAME:
            countries.add(_CODE_BY_NAME[key])
        elif text[:_MAX_UNKNOWN_LENGTH] not in unknown:
            unknown.append(text[:_MAX_UNKNOWN_LENGTH])

    if worldwide:
        regions, countries = set(), set()
    return Places(worldwide, tuple(sorted(regions)), tuple(sorted(countries)), tuple(unknown))
