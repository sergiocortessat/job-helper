"""The filters of a search profile. An empty filter does nothing.

Data that an offer does not have never leaves it out: it adds a notice instead.
"""

import re
from collections.abc import Iterable
from datetime import date

from job_helper.domain.languages import EXTRA_MARKS, LANGUAGES, REQUIREMENT_MARKS, Language
from job_helper.domain.offers.offer import FoundOffer, Offer
from job_helper.domain.profiles.search_profile import Filters
from job_helper.domain.search.verdict import NoticeCode, RuleCode, Verdict
from job_helper.shared.text import contains_term, normalize, split_sentences

# With one of these, a language is an extra and not a requirement.
OPTIONAL_LANGUAGE_MARKS = (*EXTRA_MARKS, "preferred", "bonus", "desirable")
# One of these between two languages offers a choice: "English or German".
LANGUAGE_CHOICE_WORDS = ("or", "o", "u", "/")
# "polish" in lower case is the verb, not the language.
_POLISH_LANGUAGE = re.compile(r"(?<!\w)P(?:olish|OLISH)(?!\w)")


def check_filters(offer: FoundOffer | Offer, filters: Filters, *, today: date) -> Verdict:
    """Run the filters in order. The first one that leaves the offer out wins."""
    notices: list[NoticeCode] = []
    rule = _find_excluding_rule(offer, filters, today, notices)
    if rule is not None:
        return Verdict(excluded_rule=rule)
    return Verdict(notices=tuple(notices))


def _find_excluding_rule(
    offer: FoundOffer | Offer, filters: Filters, today: date, notices: list[NoticeCode]
) -> RuleCode | None:
    """The first rule that leaves the offer out. It adds the notices it finds to `notices`."""
    if filters.excluded_companies:
        if offer.company is None:
            notices.append("company_unknown")
        elif _has_any(offer.company, filters.excluded_companies):
            return "excluded_company"

    if _has_any(offer.title, filters.excluded_title_words):
        return "excluded_title_word"

    if filters.excluded_contract_types:
        contract_types = _split_values(offer.contract_type)
        if not contract_types:
            notices.append("contract_type_unknown")
        elif _all_excluded(contract_types, filters.excluded_contract_types):
            return "excluded_contract_type"

    if filters.excluded_seniority:
        levels = _split_values(offer.seniority)
        if not levels:
            notices.append("seniority_unknown")
        elif _all_excluded(levels, filters.excluded_seniority):
            return "excluded_seniority"

    if filters.workplace:
        if offer.workplace is None:
            notices.append("workplace_unknown")
        elif offer.workplace not in filters.workplace:
            return "workplace_not_wanted"

    if filters.max_offer_age_days is not None:
        if offer.posted_on is None:
            notices.append("posting_date_unknown")
        elif (today - offer.posted_on).days > filters.max_offer_age_days:
            return "offer_too_old"

    return _find_excluding_text_rule(offer, filters, notices)


def _find_excluding_text_rule(
    offer: FoundOffer | Offer, filters: Filters, notices: list[NoticeCode]
) -> RuleCode | None:
    """The rules that read the description. Technologies are also searched in the title."""
    description = offer.description or ""
    reads_description = (
        filters.excluded_technologies
        or filters.excluded_description_words
        or filters.accepted_languages
    )
    if reads_description and not description:
        notices.append("description_missing")

    technologies = filters.excluded_technologies
    if _has_any(offer.title, technologies) or _has_any(description, technologies):
        return "excluded_technology"
    if _has_any(description, filters.excluded_description_words):
        return "excluded_description_word"
    if filters.accepted_languages and _requires_other_language(
        description, filters.accepted_languages
    ):
        return "language_not_accepted"
    return None


def _has_any(text: str, terms: Iterable[str]) -> bool:
    return any(contains_term(text, term) for term in terms)


def _split_values(value: str | None) -> list[str]:
    """The values of a detail such as "Mid-level, Senior"."""
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _all_excluded(values: list[str], excluded: tuple[str, ...]) -> bool:
    return all(_has_any(value, excluded) for value in values)


def _requires_other_language(description: str, accepted_codes: tuple[str, ...]) -> bool:
    """Some sentence requires a language that is not accepted."""
    accepted = [language for language in LANGUAGES if language.code in accepted_codes]
    rejected = [language for language in LANGUAGES if language.code not in accepted_codes]
    for sentence in split_sentences(description):
        if not _has_any(sentence, REQUIREMENT_MARKS):
            continue
        if _has_any(sentence, OPTIONAL_LANGUAGE_MARKS):
            continue
        names_rejected = any(
            _names_language(sentence, name) for language in rejected for name in language.names
        )
        if names_rejected and not _offers_accepted_choice(sentence, accepted):
            return True
    return False


def _names_language(sentence: str, name: str) -> bool:
    if name == "polish":
        return _POLISH_LANGUAGE.search(sentence) is not None
    return contains_term(sentence, name)


def _offers_accepted_choice(sentence: str, accepted: list[Language]) -> bool:
    """The sentence names an accepted language, with "or" between the languages it names."""
    words = re.findall(r"\w+|/", normalize(sentence))
    all_names = {normalize(name) for language in LANGUAGES for name in language.names}
    accepted_names = {normalize(name) for language in accepted for name in language.names}
    positions = [index for index, word in enumerate(words) if word in all_names]
    if not any(words[index] in accepted_names for index in positions):
        return False
    between_languages = words[positions[0] : positions[-1]]
    return any(word in LANGUAGE_CHOICE_WORDS for word in between_languages)
