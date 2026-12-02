import copy
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria, ResolvedSearch, resolve_searches
from job_helper.domain.models import Exclusion, JobPosting, SubScores

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "criteria.example.yaml"

EXCLUSION_LISTS = (
    "title_keywords",
    "description_keywords",
    "technologies",
    "seniority",
    "companies",
    "sectors",
    "contract_types",
)


def template_data() -> dict:
    return yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))


def error_locations(data: dict) -> list[tuple]:
    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)
    return [tuple(error["loc"]) for error in info.value.errors()]


def with_value(path: tuple[str, ...], value) -> dict:
    data = copy.deepcopy(template_data())
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


def test_template_is_valid():
    criteria = Criteria.model_validate(template_data())

    assert criteria.languages.accepted == ["español", "inglés"]
    assert "required_languages" not in type(criteria.exclusions).model_fields
    assert criteria.rubric.weights.stack == 35
    assert criteria.pacing.between_actions_s.min == 4
    assert criteria.pacing.between_actions_s.max == 12


def test_weights_must_sum_100():
    data = with_value(("rubric", "weights", "stack"), 40)

    assert error_locations(data) == [("rubric", "weights")]


@pytest.mark.parametrize(
    "path",
    [
        ("typing_ms_per_char",),
        ("between_actions_s",),
        ("long_pause", "seconds"),
    ],
)
def test_range_min_not_above_max(path):
    data = template_data()
    target = data["pacing"]
    for key in path:
        target = target[key]
    target["min"], target["max"] = 12, 4

    assert error_locations(data) == [("pacing", *path)]


def test_range_min_equal_to_max_is_valid():
    data = with_value(("pacing", "between_actions_s"), {"min": 5, "max": 5})

    criteria = Criteria.model_validate(data)

    assert criteria.pacing.between_actions_s.min == criteria.pacing.between_actions_s.max == 5


def test_unknown_key_rejected():
    data = with_value(("exclusions", "required_languages"), ["alemán"])
    assert error_locations(data) == [("exclusions", "required_languages")]

    data = template_data()
    data["tresholds"] = data["thresholds"]
    assert error_locations(data) == [("tresholds",)]


def test_misspelled_section_reports_missing_section():
    data = template_data()
    data["tresholds"] = data.pop("thresholds")

    assert set(error_locations(data)) == {("tresholds",), ("thresholds",)}


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("thresholds", "top_n"), 0),
        (("thresholds", "min_score"), 120),
        (("thresholds", "min_score"), -1),
        (("limits", "max_jobs_opened"), 0),
        (("limits", "max_searches"), 0),
        (("pacing", "long_pause", "every_n_opens"), 0),
        (("rubric", "weights", "salary"), -1),
    ],
)
def test_limits_and_thresholds_bounds(path, value):
    data = with_value(path, value)

    locations = error_locations(data)

    assert path in locations


def test_missing_weight_rejected():
    data = template_data()
    del data["rubric"]["weights"]["company_size"]

    assert ("rubric", "weights", "company_size") in error_locations(data)


@pytest.mark.parametrize(
    "accepted",
    [
        ["español", "klingon"],
        [],
    ],
)
def test_accepted_language_in_vocabulary(accepted):
    data = with_value(("languages", "accepted"), accepted)

    assert error_locations(data) == [("languages", "accepted")]


def test_accepted_language_english_name_and_accents_are_valid():
    data = with_value(("languages", "accepted"), ["Spanish", "ingles"])

    criteria = Criteria.model_validate(data)

    assert criteria.languages.accepted == ["Spanish", "ingles"]


def test_exclusion_lists_default_to_empty():
    data = with_value(("exclusions",), {})

    criteria = Criteria.model_validate(data)

    for key in EXCLUSION_LISTS:
        assert getattr(criteria.exclusions, key) == [], key


def test_exclusion_entries_normalize_to_groups():
    entries = ["PHP", ["prácticas", "internship", "intern"]]
    data = with_value(("exclusions", "title_keywords"), entries)

    criteria = Criteria.model_validate(data)

    assert criteria.exclusions.title_keywords == [
        ("PHP",),
        ("prácticas", "internship", "intern"),
    ]


@pytest.mark.parametrize("field", EXCLUSION_LISTS)
def test_every_exclusion_field_accepts_groups(field):
    data = with_value(("exclusions",), {field: ["uno", ["dos", "two"]]})

    criteria = Criteria.model_validate(data)

    assert getattr(criteria.exclusions, field) == [("uno",), ("dos", "two")]


@pytest.mark.parametrize(
    "entry",
    [[], "", "   ", ["prácticas", ""], ["prácticas", "  "]],
    ids=["empty-list", "empty-term", "blank-term", "empty-in-group", "blank-in-group"],
)
def test_empty_exclusion_group_rejected(entry):
    data = with_value(("exclusions", "title_keywords"), ["PHP", entry])

    assert error_locations(data) == [("exclusions", "title_keywords")]


def test_group_with_repeated_terms_is_valid():
    data = with_value(("exclusions", "title_keywords"), [["intern", "intern", "internship"]])

    criteria = Criteria.model_validate(data)

    assert criteria.exclusions.title_keywords == [("intern", "intern", "internship")]


@pytest.mark.parametrize(
    "section",
    ["searches", "exclusions", "languages", "rubric", "thresholds", "limits", "pacing"],
)
def test_sections_are_required(section):
    data = template_data()
    del data[section]

    assert error_locations(data) == [(section,)]


def valid_subscores(**overrides) -> dict:
    values = {
        "stack": 8,
        "seniority": 7,
        "workplace_location": 10,
        "salary": None,
        "company_trust": 0,
        "company_size": 5,
    }
    values.update(overrides)
    return values


def test_subscores_accept_bounds_and_missing_salary():
    scores = SubScores(**valid_subscores(stack=0, workplace_location=10))

    assert scores.salary is None
    assert scores.reasons == {}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("stack", -0.1),
        ("seniority", 10.5),
        ("workplace_location", 11),
        ("salary", -1),
        ("salary", 11),
        ("company_trust", -1),
        ("company_size", 10.01),
    ],
)
def test_subscore_out_of_range_rejected(field, value):
    with pytest.raises(ValidationError) as info:
        SubScores(**valid_subscores(**{field: value}))

    assert [tuple(error["loc"]) for error in info.value.errors()] == [(field,)]


def sample_posting() -> JobPosting:
    return JobPosting(
        job_id="4000000001",
        title="Backend Python",
        company="Empresa Ficticia S.L.",
        location="Valencia",
        workplace="hybrid",
        is_repost=False,
        url="https://www.linkedin.com/jobs/view/4000000001/",
    )


@pytest.mark.parametrize(
    ("build", "field", "value"),
    [
        (lambda: Criteria.model_validate(template_data()), "thresholds", None),
        (lambda: Criteria.model_validate(template_data()).thresholds, "top_n", 3),
        (lambda: Criteria.model_validate(template_data()).languages, "accepted", []),
        (sample_posting, "title", "Otro título"),
        (lambda: SubScores(**valid_subscores()), "stack", 1),
        (lambda: Exclusion(rule="companies", matched="X"), "matched", "Y"),
    ],
)
def test_frozen_models_reject_assignment(build, field, value):
    instance = build()

    with pytest.raises(ValidationError):
        setattr(instance, field, value)


def test_posting_unread_fields_default_to_none():
    posting = sample_posting()

    for field in ("description", "salary_text", "seniority", "contract_type", "sector"):
        assert getattr(posting, field) is None, field


@pytest.mark.parametrize(
    ("workplace", "expected"),
    [
        (["Remoto"], ("remote",)),
        (["En  remoto", "teletrabajo"], ("remote",)),
        (["HÍBRIDO"], ("hybrid",)),
        (["Presencial"], ("on_site",)),
        (["on site"], ("on_site",)),
        (["remote", "remoto", "hybrid"], ("remote", "hybrid")),
    ],
)
def test_search_workplace_canonical_and_deduplicated(workplace, expected):
    data = with_value(
        ("searches",), [{"keywords": "python", "location": "x", "workplace": workplace}]
    )

    assert Criteria.model_validate(data).searches[0].workplace == expected


def test_unknown_workplace_rejected_naming_the_value():
    data = with_value(
        ("searches",), [{"keywords": "python", "location": "x", "workplace": ["oficina"]}]
    )

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    errors = info.value.errors()
    assert [tuple(e["loc"]) for e in errors] == [("searches", 0, "workplace")]
    assert "oficina" in errors[0]["msg"]
    assert "remote" in errors[0]["msg"]


def test_empty_workplace_rejected():
    data = with_value(("searches",), [{"keywords": "python", "location": "x", "workplace": []}])

    assert error_locations(data) == [("searches", 0, "workplace")]


def test_dumped_criteria_validates_to_the_same_result():
    data = with_value(
        ("searches",), [{"keywords": "python", "location": "x", "workplace": ["presencial"]}]
    )
    criteria = Criteria.model_validate(data)

    again = Criteria.model_validate(criteria.model_dump())

    assert criteria.searches[0].workplace == ("on_site",)
    assert again == criteria


LOCATIONS = {
    "europa": {
        "aliases": ["Europa", "Europe", "EU", "UE", "Unión Europea", "European Union", "EMEA"],
        "linkedin": "European Union",
    },
    "polonia": {"aliases": ["Polonia", "Poland", "Polska"], "linkedin": "Poland"},
}


def search(location: str, workplace=("remote",), keywords: str = "python") -> dict:
    return {"keywords": keywords, "location": location, "workplace": list(workplace)}


def with_locations(locations: dict, searches: list[dict], max_searches: int = 10) -> dict:
    data = copy.deepcopy(template_data())
    data["locations"] = locations
    data["searches"] = searches
    data["limits"]["max_searches"] = max_searches
    return data


def test_locations_default_to_empty():
    data = template_data()
    del data["locations"]

    assert Criteria.model_validate(data).locations == {}


@pytest.mark.parametrize(
    ("linkedin", "expected"),
    [
        ("Poland", ("Poland",)),
        (["Germany", "Austria"], ("Germany", "Austria")),
    ],
)
def test_location_linkedin_str_or_list(linkedin, expected):
    data = with_locations({"dach": {"linkedin": linkedin}}, [search("x")])

    assert Criteria.model_validate(data).locations["dach"].linkedin == expected


@pytest.mark.parametrize(
    "group",
    [
        {"linkedin": []},
        {"aliases": ["DACH"]},
        {"linkedin": ""},
        {"linkedin": "  "},
        {"linkedin": ["Germany", ""]},
    ],
    ids=["empty-list", "missing", "empty-text", "blank-text", "empty-in-list"],
)
def test_location_without_linkedin_rejected(group):
    data = with_locations({"dach": group}, [search("x")])

    assert all(loc[:2] == ("locations", "dach") for loc in error_locations(data))


@pytest.mark.parametrize("alias", ["", "   "])
def test_blank_location_alias_rejected(alias):
    data = with_locations({"dach": {"aliases": [alias], "linkedin": "Germany"}}, [search("x")])

    assert error_locations(data) == [("locations", "dach", "aliases")]


def test_unknown_location_group_key_rejected():
    data = with_locations({"dach": {"linkedin": "Germany", "alias": ["DACH"]}}, [search("x")])

    assert error_locations(data) == [("locations", "dach", "alias")]


@pytest.mark.parametrize(
    "locations",
    [
        {
            "europa": {"aliases": ["Europe", "Poland"], "linkedin": "European Union"},
            "polonia": {"aliases": ["Polonia", "Poland"], "linkedin": "Poland"},
        },
        {
            "europa": {"aliases": ["polonia"], "linkedin": "European Union"},
            "polonia": {"linkedin": "Poland"},
        },
        {
            "europa": {"aliases": ["EUROPA"], "linkedin": "European Union"},
            "ue": {"aliases": ["europa"], "linkedin": "European Union"},
        },
    ],
    ids=["alias-in-two-groups", "name-is-alias-of-other", "case-insensitive"],
)
def test_duplicate_alias_across_groups_rejected(locations):
    data = with_locations(locations, [search("x")])

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    errors = info.value.errors()
    assert [tuple(e["loc"]) for e in errors] == [("locations",)]
    assert "dos grupos" in errors[0]["msg"]


def test_duplicate_alias_error_names_text_and_groups():
    data = with_locations(
        {
            "europa": {"aliases": ["Poland"], "linkedin": "European Union"},
            "polonia": {"aliases": ["Poland"], "linkedin": "Poland"},
        },
        [search("x")],
    )

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    message = info.value.errors()[0]["msg"]
    assert all(text in message for text in ("Poland", "europa", "polonia"))


def test_repeated_alias_within_group_or_equal_to_name_is_valid():
    locations = {"polonia": {"aliases": ["Poland", "poland", "Polonia"], "linkedin": "Poland"}}
    data = with_locations(locations, [search("poland")])

    assert Criteria.model_validate(data).locations["polonia"].aliases == (
        "Poland",
        "poland",
        "Polonia",
    )


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("POLAND", "Poland"),
        ("union europea", "European Union"),
        ("europa", "European Union"),
        ("Polonia", "Poland"),
        ("  Polska ", "Poland"),
    ],
)
def test_resolve_by_alias_ignores_case_and_accents(location, expected):
    criteria = Criteria.model_validate(with_locations(LOCATIONS, [search(location)]))

    assert [r.location for r in resolve_searches(criteria)] == [expected]


def test_unmatched_location_passes_through():
    criteria = Criteria.model_validate(with_locations(LOCATIONS, [search("España")]))

    assert [r.location for r in resolve_searches(criteria)] == ["España"]


def test_without_locations_each_search_goes_as_written_and_counts_once():
    searches = [search("España"), search("Europa", ["hybrid"])]
    criteria = Criteria.model_validate(with_locations({}, searches, max_searches=2))

    assert [r.location for r in resolve_searches(criteria)] == ["España", "Europa"]


def test_resolution_expands_linkedin_locations_in_order():
    locations = {"dach": {"aliases": ["DACH"], "linkedin": ["Germany", "Austria"]}}
    searches = [search("Spain", ["hybrid"], "go"), search("dach", ["remote", "hybrid"], "rust")]
    criteria = Criteria.model_validate(with_locations(locations, searches))

    assert resolve_searches(criteria) == [
        ResolvedSearch(keywords="go", location="Spain", workplace=("hybrid",)),
        ResolvedSearch(keywords="rust", location="Germany", workplace=("remote", "hybrid")),
        ResolvedSearch(keywords="rust", location="Austria", workplace=("remote", "hybrid")),
    ]


def test_aliases_do_not_multiply_searches():
    criteria = Criteria.model_validate(with_locations(LOCATIONS, [search("Europe")]))

    assert len(resolve_searches(criteria)) == 1


def test_resolved_search_is_frozen():
    resolved = ResolvedSearch(keywords="x", location="y", workplace=("remote",))

    with pytest.raises(ValidationError):
        resolved.location = "z"


def test_search_budget_exceeded():
    locations = {**LOCATIONS, "polonia": {**LOCATIONS["polonia"], "linkedin": ["Poland", "Warsaw"]}}
    searches = [search("Europa"), search("Polonia"), search("España")]

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(with_locations(locations, searches, max_searches=3))

    errors = info.value.errors()
    assert [tuple(e["loc"]) for e in errors] == [()]
    assert "4" in errors[0]["msg"]
    assert "3" in errors[0]["msg"]


def test_search_budget_met_passes():
    locations = {**LOCATIONS, "polonia": {**LOCATIONS["polonia"], "linkedin": ["Poland", "Warsaw"]}}
    searches = [search("Europa"), search("Polonia"), search("España")]

    criteria = Criteria.model_validate(with_locations(locations, searches, max_searches=4))

    assert len(resolve_searches(criteria)) == 4


def template_criteria() -> Criteria:
    return Criteria.model_validate(template_data())


def test_template_declares_europa_and_polonia_locations():
    locations = template_criteria().locations

    assert set(locations) == {"europa", "polonia"}
    assert locations["europa"].linkedin == ("European Union",)
    assert set(locations["europa"].aliases) == {
        "Europa",
        "Europe",
        "EU",
        "UE",
        "Unión Europea",
        "European Union",
        "EMEA",
    }
    assert locations["polonia"].linkedin == ("Poland",)
    assert set(locations["polonia"].aliases) == {"Polonia", "Poland", "Polska"}


def test_template_exclusion_groups_are_bilingual():
    exclusions = template_criteria().exclusions
    all_groups = [group for field in EXCLUSION_LISTS for group in getattr(exclusions, field)]

    assert ("prácticas", "internship", "intern") in exclusions.title_keywords
    assert ("guardias 24/7", "on-call 24/7") in exclusions.description_keywords
    for group in [
        ("becario", "trainee"),
        ("100% presencial", "fully on-site"),
        ("turnos rotativos", "rotating shifts"),
        ("apuestas", "gambling", "betting"),
        ("criptomonedas", "crypto"),
        ("autónomo", "freelance", "contractor"),
    ]:
        assert group in all_groups, group


def test_template_keeps_php_as_single_term_in_title_keywords():
    assert ("PHP",) in template_criteria().exclusions.title_keywords


def test_resolve_template_searches():
    assert resolve_searches(template_criteria()) == [
        ResolvedSearch(keywords="Backend Python", location="European Union", workplace=("remote",)),
        ResolvedSearch(keywords="FastAPI developer", location="Poland", workplace=("remote",)),
        ResolvedSearch(
            keywords="Python PostgreSQL AWS", location="España", workplace=("remote", "hybrid")
        ),
    ]


def test_template_search_budget_is_three():
    criteria = template_criteria()

    assert criteria.limits.max_searches == 3
    assert len(resolve_searches(criteria)) == 3
