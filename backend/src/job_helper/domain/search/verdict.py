"""The codes and the result of checking one offer against one search profile."""

from dataclasses import dataclass
from typing import Literal, get_args

# Why an offer is left out, in the order in which the rules run.
RuleCode = Literal[
    "title_not_matched",
    "excluded_company",
    "excluded_title_word",
    "excluded_contract_type",
    "excluded_seniority",
    "workplace_not_wanted",
    "offer_too_old",
    "excluded_technology",
    "excluded_description_word",
    "language_not_accepted",
    "outside_search_areas",
    "hiring_excludes_country",
]
RULE_CODES: tuple[RuleCode, ...] = get_args(RuleCode)

# What the person should check in an offer that stays.
NoticeCode = Literal[
    "company_unknown",
    "contract_type_unknown",
    "seniority_unknown",
    "workplace_unknown",
    "posting_date_unknown",
    "description_missing",
    "location_unknown",
    "location_check_hiring",
    "location_text_restricts",
    "salary_not_stated",
]
NOTICE_CODES: tuple[NoticeCode, ...] = get_args(NoticeCode)


@dataclass(frozen=True)
class Verdict:
    """The first rule that left the offer out, or the notices of an offer that stays."""

    excluded_rule: RuleCode | None = None
    notices: tuple[NoticeCode, ...] = ()

    @property
    def passed(self) -> bool:
        return self.excluded_rule is None
