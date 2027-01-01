"""Says whether the text of an offer clearly refuses people from one country.

Every doubt means "no, it does not". A sentence is read as a list of words and punctuation marks.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from functools import cache
from typing import NamedTuple

from job_helper.domain.languages import EXTRA_MARKS
from job_helper.domain.place_names import (
    COUNTRY_NAMES,
    REGION_NAMES,
    SPANISH_COUNTRY_NAMES,
    SPANISH_REGION_NAMES,
)
from job_helper.domain.regions import REGION_COUNTRIES
from job_helper.shared.text import normalize, split_sentences

# --- The phrases that limit where a person can be ---

# The place comes after the phrase.
PHRASES_BEFORE_PLACE = (
    "must be based in",
    "must be located in",
    "must live in",
    "must reside in",
    "only open to candidates in",
    "only open to candidates based in",
    "only open to candidates located in",
    "imprescindible residir en",
    "imprescindible vivir en",
    "obligatorio residir en",
    "debes residir en",
    "debe residir en",
    "solo para residentes en",
    "solo para residentes de",
)
# "residents of <place> only"
RESIDENTS_PHRASE = "residents of"
# "<place> only" and "solo <place>"
ONLY_AFTER_PLACE = "only"
ONLY_BEFORE_PLACE = "solo"

# --- The words around a place ---

ARTICLES = ("the", "el", "la", "los", "las")
# What joins several places in one list.
PLACE_SEPARATORS = (",", "/", "&", "and", "or", "y", "e", "o", "u")
# One of these after the places offers something else: "Germany or nearby".
ALTERNATIVE_WORDS = ("or", "o", "u", "/", "+")
# What can stand between the places and that word: "Germany (or nearby)", "Germany and/or".
BEFORE_ALTERNATIVE = ("(", ",", ";", "-", "–", "and", "y", "e")
# With one of these after it, a name is a city, an office or a time zone.
NOT_THE_PLACE_BEFORE = ("city", "office", "time", "timezone", "timezones", "hours")

# --- The conditions of the "only" forms ---

# They can start a sentence, follow a punctuation mark or follow one of these words.
WORDS_BEFORE_ONLY_FORM = (
    "is",
    "are",
    "remote",
    "to",
    "for",
    "within",
    "in",
    "es",
    "remoto",
    "para",
)
# They must end the sentence or be followed by punctuation or one of these words.
WORDS_AFTER_ONLY_FORM = ("candidates", "applicants", "residents", "remote")
# In the description, "only" forms and "residents of" count only in a sentence made of places,
# "only" or "solo" and the words of these two tables, with at least one word of the first one.
# Any other word may change what the sentence is about. Spanish words go without accents.
WORDS_ABOUT_THE_JOB_OR_PLACE = tuple(
    (
        "location place country countries region remote remotely working work job role position "
        "vacancy based open available hiring candidates applicants residents living "
        "ubicacion lugar pais paises remoto remota teletrabajo trabajo puesto posicion vacante "
        "candidatos candidatas residentes"
    ).split()
)
WORDS_THAT_SAY_NOTHING_ALONE = tuple(
    (
        "fully 100 from in to for within is are this the a an and located opportunity hire hired "
        "employees apply can now "
        "para en desde es este esta de el la los las un una y"
    ).split()
)

# --- What makes a sentence unclear ---

# These speak of something else than the person. In the title they cancel the "only" forms,
# and right before a phrase they cancel it: "Our office must be located in Germany".
WORDS_ABOUT_SOMETHING_ELSE = (
    "office",
    "offices",
    "headquarters",
    "company",
    "work permit",
    "visa",
    "time zone",
    "timezone",
    "hours",
    "oficina",
    "oficinas",
    "sede",
    "empresa",
    "permiso de trabajo",
    "visado",
    "zona horaria",
    "huso horario",
    "horario",
)

# "n't" is read as "not".
NEGATIONS = ("not", "no", "never", "cannot", "without", "nor", "ni", "sin", "nunca", "tampoco")
PREFERENCE_MARKS = (
    *EXTRA_MARKS,
    "prefer",
    "preferred",
    "preferably",
    "bonus",
    "desirable",
    "ideally",
)
WORLDWIDE_PHRASES = (
    "worldwide",
    "anywhere in the world",
    "todo el mundo",
    "cualquier parte del mundo",
)

# --- Place names ---

EXTRA_REGION_NAMES: Mapping[str, tuple[str, ...]] = {
    "South America": ("latin_america",),
    "European Union": ("europe",),
}
# Short forms that only count in capitals, so "us" is not a country.
CAPITAL_COUNTRY_FORMS: Mapping[str, str] = {"US": "US", "EEUU": "US"}
CAPITAL_REGION_FORMS: Mapping[str, str] = {"EU": "europe", "EEA": "europe", "UE": "europe"}
# Written without dots before the text is split, so their dots do not end a sentence.
DOTTED_FORMS = (
    ("U.S.A.", "USA"),
    ("U.S.", "US"),
    ("U.K.", "UK"),
    ("E.U.", "EU"),
    ("EE. UU.", "EEUU"),
    ("EE.UU.", "EEUU"),
)
# Also a state of the United States and a city of Spain, so they are never read as a country.
AMBIGUOUS_NAMES = ("georgia", "granada")

# A word, or one punctuation mark.
_TOKEN = re.compile(r"\w+|[^\w\s]")


class _Token(NamedTuple):
    text: str  # as written
    word: str  # without capitals or accents


class _Limit(NamedTuple):
    start: int  # position where the phrase starts
    countries: frozenset[str]  # the only countries it allows


class _Place(NamedTuple):
    words: tuple[str, ...]
    countries: frozenset[str]
    only_in_capitals: bool


class _PlaceList(NamedTuple):
    countries: frozenset[str]
    end: int  # position of the first token after the places


def text_says_no(title: str, description: str | None, work_country: str) -> bool:
    """Say whether some sentence clearly refuses people from `work_country`."""
    if _sentence_says_no(_tokenize(_simplify(title)), work_country, is_title=True):
        return True
    return any(
        _sentence_says_no(_tokenize(sentence), work_country, is_title=False)
        for sentence in split_sentences(_simplify(description or ""))
    )


def _simplify(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    for dotted, plain in DOTTED_FORMS:
        text = text.replace(dotted, plain)
    return text.replace("\u2019", "'").replace("n't", " not")


def _tokenize(text: str) -> list[_Token]:
    return [_Token(found, normalize(found)) for found in _TOKEN.findall(text)]


@cache
def _words(text: str) -> tuple[str, ...]:
    return tuple(token.word for token in _tokenize(_simplify(text)))


def _build_places() -> Mapping[str, list[_Place]]:
    """Every name of a country or region, by its first word. The longest ones come first."""
    places = []
    for table in (COUNTRY_NAMES, SPANISH_COUNTRY_NAMES):
        for code, names in table.items():
            places += [_Place(_words(name), frozenset((code,)), False) for name in names]
    for table in (REGION_NAMES, SPANISH_REGION_NAMES, EXTRA_REGION_NAMES):
        for name, regions in table.items():
            countries = frozenset().union(*(REGION_COUNTRIES[region] for region in regions))
            places.append(_Place(_words(name), countries, False))
    for form, code in CAPITAL_COUNTRY_FORMS.items():
        places.append(_Place((form,), frozenset((code,)), True))
    for form, region in CAPITAL_REGION_FORMS.items():
        places.append(_Place((form,), REGION_COUNTRIES[region], True))
    allowed = (place for place in places if " ".join(place.words) not in AMBIGUOUS_NAMES)
    by_first_word: dict[str, list[_Place]] = {}
    for place in sorted(allowed, key=lambda place: len(place.words), reverse=True):
        by_first_word.setdefault(normalize(place.words[0]), []).append(place)
    return by_first_word


_PLACES = _build_places()


def _sentence_says_no(tokens: list[_Token], work_country: str, *, is_title: bool) -> bool:
    refuses = any(
        work_country not in limit.countries and not _has_negation(tokens[: limit.start])
        for limit in _find_limits(tokens, is_title)
    )
    return refuses and not _has_preference(tokens) and not _welcomes_country(tokens, work_country)


def _has_preference(tokens: list[_Token]) -> bool:
    return _mentions(tokens, PREFERENCE_MARKS)


def _welcomes_country(tokens: list[_Token], work_country: str) -> bool:
    """The sentence says the whole world, or names a place that has the person's country."""
    if _mentions(tokens, WORLDWIDE_PHRASES):
        return True
    for position in range(len(tokens)):
        found = _read_place(tokens, position)
        if found is not None and work_country in found.countries:
            return True
    return False


def _has_negation(tokens: list[_Token]) -> bool:
    return any(token.word in NEGATIONS for token in tokens)


def _find_limits(tokens: list[_Token], is_title: bool) -> Iterable[_Limit]:
    """Every phrase of a sentence that limits where a person can be."""
    if is_title:
        only_forms_count = not _mentions(tokens, WORDS_ABOUT_SOMETHING_ELSE)
    else:
        only_forms_count = _only_says_where_the_job_is(tokens)
    for position in range(len(tokens)):
        yield from _phrase_before_place(tokens, position)
        if only_forms_count:
            yield from _residents_only(tokens, position)
            yield from _place_then_only(tokens, position)
            yield from _only_then_place(tokens, position)


def _only_says_where_the_job_is(tokens: list[_Token]) -> bool:
    """Every word is a place or a known one, and at least one is about the job or the place."""
    filler = (*WORDS_THAT_SAY_NOTHING_ALONE, ONLY_AFTER_PLACE, ONLY_BEFORE_PLACE)
    about_the_job = False
    position = 0
    while position < len(tokens):
        word = tokens[position].word
        place = _read_place(tokens, position)
        if place is not None:
            position = place.end
        elif _starts_with(tokens, position, _words(RESIDENTS_PHRASE)):
            about_the_job = True
            position += len(_words(RESIDENTS_PHRASE))
        elif word in WORDS_ABOUT_THE_JOB_OR_PLACE:
            about_the_job = True
            position += 1
        elif _is_punctuation(word) or word in filler:
            position += 1
        else:
            return False
    return about_the_job


def _phrase_before_place(tokens: list[_Token], position: int) -> Iterable[_Limit]:
    """ "must be based in <places>" """
    if _follows_something_else(tokens, position):
        return
    for phrase in PHRASES_BEFORE_PLACE:
        words = _words(phrase)
        if _starts_with(tokens, position, words):
            places = _read_place_list(tokens, position + len(words))
            if places is not None and not _has_alternative(tokens, places.end):
                yield _Limit(position, places.countries)


def _follows_something_else(tokens: list[_Token], position: int) -> bool:
    """The word right before `position` speaks of something else than the person."""
    for phrase in WORDS_ABOUT_SOMETHING_ELSE:
        words = _words(phrase)
        start = position - len(words)
        if start >= 0 and _starts_with(tokens, start, words):
            return True
    return False


def _residents_only(tokens: list[_Token], position: int) -> Iterable[_Limit]:
    """ "residents of <places> only" """
    words = _words(RESIDENTS_PHRASE)
    if not _starts_with(tokens, position, words):
        return
    places = _read_place_list(tokens, position + len(words))
    if places is not None and _starts_with(tokens, places.end, (ONLY_AFTER_PLACE,)):
        yield _Limit(position, places.countries)


def _place_then_only(tokens: list[_Token], position: int) -> Iterable[_Limit]:
    """ "<places> only" and "<places>-only" """
    if not _can_start_only_form(tokens, position):
        return
    places = _read_place_list(tokens, position)
    if places is None:
        return
    only = places.end
    if _starts_with(tokens, only, ("-",)):
        only += 1
    if _starts_with(tokens, only, (ONLY_AFTER_PLACE,)) and _can_end_only_form(tokens, only + 1):
        yield _Limit(position, places.countries)


def _only_then_place(tokens: list[_Token], position: int) -> Iterable[_Limit]:
    """ "solo <places>" """
    if not _starts_with(tokens, position, (ONLY_BEFORE_PLACE,)):
        return
    if not _can_start_only_form(tokens, position):
        return
    places = _read_place_list(tokens, position + 1)
    if places is not None and _can_end_only_form(tokens, places.end):
        yield _Limit(position, places.countries)


def _can_start_only_form(tokens: list[_Token], position: int) -> bool:
    # An article before the places does not count: "for the UK only".
    if position > 0 and tokens[position - 1].word in ARTICLES:
        position -= 1
    if position == 0:
        return True
    previous = tokens[position - 1].word
    return _is_punctuation(previous) or previous in WORDS_BEFORE_ONLY_FORM


def _can_end_only_form(tokens: list[_Token], position: int) -> bool:
    if position >= len(tokens):
        return True
    following = tokens[position].word
    return _is_punctuation(following) or following in WORDS_AFTER_ONLY_FORM


def _read_place_list(tokens: list[_Token], position: int) -> _PlaceList | None:
    """The places that start at `position`, such as "the UK, Ireland or Spain"."""
    place = _read_place_after_article(tokens, position)
    if place is None:
        return None
    countries = set(place.countries)
    end = place.end
    while True:
        after_separators = end
        while after_separators < len(tokens) and tokens[after_separators].word in PLACE_SEPARATORS:
            after_separators += 1
        if after_separators == end:
            break
        place = _read_place_after_article(tokens, after_separators)
        if place is None:
            break
        countries |= place.countries
        end = place.end
    return _PlaceList(frozenset(countries), end)


def _read_place_after_article(tokens: list[_Token], position: int) -> _PlaceList | None:
    if position < len(tokens) and tokens[position].word in ARTICLES:
        position += 1
    return _read_place(tokens, position)


def _read_place(tokens: list[_Token], position: int) -> _PlaceList | None:
    """The one place whose name starts at `position`, if any."""
    if position >= len(tokens):
        return None
    for place in _PLACES.get(tokens[position].word, ()):
        end = position + len(place.words)
        if place.only_in_capitals:
            found = tuple(token.text for token in tokens[position:end]) == place.words
        else:
            found = _starts_with(tokens, position, place.words)
        if found:
            if end < len(tokens) and tokens[end].word in NOT_THE_PLACE_BEFORE:
                return None
            return _PlaceList(place.countries, end)
    return None


def _has_alternative(tokens: list[_Token], position: int) -> bool:
    """The places are followed by "or" and something that is not a known place."""
    while position < len(tokens) and tokens[position].word in BEFORE_ALTERNATIVE:
        position += 1
    return position < len(tokens) and tokens[position].word in ALTERNATIVE_WORDS


def _starts_with(tokens: list[_Token], position: int, words: tuple[str, ...]) -> bool:
    return tuple(token.word for token in tokens[position : position + len(words)]) == words


def _mentions(tokens: list[_Token], phrases: Iterable[str]) -> bool:
    return any(
        _starts_with(tokens, position, _words(phrase))
        for phrase in phrases
        for position in range(len(tokens))
    )


def _is_punctuation(word: str) -> bool:
    return not word[0].isalnum()
