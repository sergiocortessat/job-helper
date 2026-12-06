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
    assert criteria.rubric.weights.stack == 40
    assert criteria.pacing.between_actions_s.min == 4
    assert criteria.pacing.between_actions_s.max == 12


def test_weights_must_sum_100():
    data = with_value(("rubric", "weights", "stack"), 45)

    assert error_locations(data) == [("rubric", "weights")]


def test_template_weights():
    weights = Criteria.model_validate(template_data()).rubric.weights

    assert weights.model_dump() == {
        "stack": 40,
        "seniority": 20,
        "workplace_location": 20,
        "salary": 12,
        "company_size": 8,
    }
    assert sum(weights.model_dump().values()) == 100


def test_old_keys_are_rejected():
    data = copy.deepcopy(template_data())
    data["rubric"]["weights"]["company_trust"] = 10

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    assert [tuple(e["loc"]) for e in info.value.errors()] == [
        ("rubric", "weights", "company_trust")
    ]


def test_max_company_pages_is_rejected():
    data = copy.deepcopy(template_data())
    data["limits"]["max_company_pages"] = 8

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    assert [tuple(e["loc"]) for e in info.value.errors()] == [("limits", "max_company_pages")]


def test_old_six_note_weights_do_not_pass():
    data = copy.deepcopy(template_data())
    data["rubric"]["weights"] = {
        "stack": 35,
        "seniority": 20,
        "workplace_location": 15,
        "salary": 12,
        "company_trust": 10,
        "company_size": 8,
    }

    assert error_locations(data) == [("rubric", "weights", "company_trust")]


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


@pytest.mark.parametrize("value", [1, 50, 10_000])
def test_min_employees_accepts_positive_integers(value):
    data = with_value(("exclusions", "min_employees"), value)

    assert Criteria.model_validate(data).exclusions.min_employees == value


def test_min_employees_is_optional():
    assert Criteria.model_validate(template_data()).exclusions.min_employees is None


@pytest.mark.parametrize("value", [0, -5, 10.5, "50", True, False])
def test_min_employees_validation(value):
    data = with_value(("exclusions", "min_employees"), value)

    assert ("exclusions", "min_employees") in error_locations(data)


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
        ("searches",), [{"keywords": "python", "location": "Europa", "workplace": workplace}]
    )

    assert Criteria.model_validate(data).searches[0].workplace == expected


def test_unknown_workplace_rejected_naming_the_value():
    data = with_value(
        ("searches",), [{"keywords": "python", "location": "Europa", "workplace": ["oficina"]}]
    )

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    errors = info.value.errors()
    assert [tuple(e["loc"]) for e in errors] == [("searches", 0, "workplace")]
    assert "oficina" in errors[0]["msg"]
    assert "remote" in errors[0]["msg"]


def test_empty_workplace_rejected():
    data = with_value(
        ("searches",), [{"keywords": "python", "location": "Europa", "workplace": []}]
    )

    assert error_locations(data) == [("searches", 0, "workplace")]


def test_dumped_criteria_validates_to_the_same_result():
    data = with_value(
        ("searches",), [{"keywords": "python", "location": "Europa", "workplace": ["presencial"]}]
    )
    criteria = Criteria.model_validate(data)

    again = Criteria.model_validate(criteria.model_dump())

    assert criteria.searches[0].workplace == ("on_site",)
    assert again == criteria


LOCATIONS = {
    "europa": {
        "aliases": ["Europa", "Europe", "EU", "UE", "Unión Europea", "European Union", "EMEA"],
        "geo_id": 91000000,
    },
    "polonia": {"aliases": ["Polonia", "Poland", "Polska"], "geo_id": 105072130},
    "espana": {"aliases": ["España", "Spain"], "geo_id": 105646813},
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
    data = with_locations({}, [])
    del data["locations"]

    assert Criteria.model_validate(data).locations == {}


@pytest.mark.parametrize(
    ("geo_id", "expected"),
    [
        (105072130, (105072130,)),
        ("105072130", (105072130,)),
        ([101282230, 103883259], (101282230, 103883259)),
    ],
    ids=["number", "text", "list"],
)
def test_location_geo_id_number_or_list(geo_id, expected):
    data = with_locations({"dach": {"aliases": ["x"], "geo_id": geo_id}}, [search("x")])

    assert Criteria.model_validate(data).locations["dach"].geo_id == expected


@pytest.mark.parametrize(
    "group",
    [
        {"geo_id": []},
        {"aliases": ["x"]},
        {"geo_id": 0},
        {"geo_id": -5},
        {"geo_id": "Germany"},
        {"geo_id": [101282230, 0]},
    ],
    ids=["empty-list", "missing", "zero", "negative", "not-a-number", "zero-in-list"],
)
def test_location_without_valid_geo_id_rejected(group):
    data = with_locations({"dach": {"aliases": ["x"], **group}}, [search("x")])

    assert all(loc[:2] == ("locations", "dach") for loc in error_locations(data))


@pytest.mark.parametrize("alias", ["", "   "])
def test_blank_location_alias_rejected(alias):
    data = with_locations({"dach": {"aliases": [alias], "geo_id": 101282230}}, [search("dach")])

    assert error_locations(data) == [("locations", "dach", "aliases")]


def test_unknown_location_group_key_rejected():
    data = with_locations({"dach": {"geo_id": 101282230, "alias": ["DACH"]}}, [search("dach")])

    assert error_locations(data) == [("locations", "dach", "alias")]


@pytest.mark.parametrize(
    "locations",
    [
        {
            "europa": {"aliases": ["Europe", "Poland"], "geo_id": 91000000},
            "polonia": {"aliases": ["Polonia", "Poland"], "geo_id": 105072130},
        },
        {
            "europa": {"aliases": ["polonia"], "geo_id": 91000000},
            "polonia": {"geo_id": 105072130},
        },
        {
            "europa": {"aliases": ["EUROPA"], "geo_id": 91000000},
            "ue": {"aliases": ["europa"], "geo_id": 91000000},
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
            "europa": {"aliases": ["Poland"], "geo_id": 91000000},
            "polonia": {"aliases": ["Poland"], "geo_id": 105072130},
        },
        [search("x")],
    )

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    message = info.value.errors()[0]["msg"]
    assert all(text in message for text in ("Poland", "europa", "polonia"))


def test_repeated_alias_within_group_or_equal_to_name_is_valid():
    locations = {"polonia": {"aliases": ["Poland", "poland", "Polonia"], "geo_id": 105072130}}
    data = with_locations(locations, [search("poland")])

    assert Criteria.model_validate(data).locations["polonia"].aliases == (
        "Poland",
        "poland",
        "Polonia",
    )


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("POLAND", 105072130),
        ("union europea", 91000000),
        ("europa", 91000000),
        ("Polonia", 105072130),
        ("  Polska ", 105072130),
        ("spain", 105646813),
    ],
)
def test_resolve_by_alias_ignores_case_and_accents(location, expected):
    criteria = Criteria.model_validate(with_locations(LOCATIONS, [search(location)]))

    assert [r.geo_id for r in resolve_searches(criteria)] == [expected]


def test_resolved_search_keeps_the_written_location():
    criteria = Criteria.model_validate(with_locations(LOCATIONS, [search("Polska")]))

    assert [r.location for r in resolve_searches(criteria)] == ["Polska"]


def test_location_without_group_rejected_with_its_name():
    searches = [search("Europa"), search("Portugal"), search("Narnia")]

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(with_locations(LOCATIONS, searches))

    errors = info.value.errors()
    assert [tuple(e["loc"]) for e in errors] == [()]
    assert "'Portugal'" in errors[0]["msg"]
    assert "'Narnia'" in errors[0]["msg"]
    assert "Europa" not in errors[0]["msg"]
    assert "geo_id" in errors[0]["msg"]


def test_without_locations_every_search_is_rejected():
    data = with_locations({}, [search("España")])

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)

    assert "'España'" in info.value.errors()[0]["msg"]


def test_resolution_expands_geo_ids_in_order():
    locations = {
        **LOCATIONS,
        "dach": {"aliases": ["DACH"], "geo_id": [101282230, 103883259]},
    }
    searches = [search("Spain", ["hybrid"], "go"), search("dach", ["remote", "hybrid"], "rust")]
    data = with_locations(locations, searches)
    data["posted_within_days"] = None
    criteria = Criteria.model_validate(data)

    assert resolve_searches(criteria) == [
        ResolvedSearch(keywords="go", location="Spain", geo_id=105646813, workplace=("hybrid",)),
        ResolvedSearch(
            keywords="rust", location="dach", geo_id=101282230, workplace=("remote", "hybrid")
        ),
        ResolvedSearch(
            keywords="rust", location="dach", geo_id=103883259, workplace=("remote", "hybrid")
        ),
    ]


def test_aliases_do_not_multiply_searches():
    criteria = Criteria.model_validate(with_locations(LOCATIONS, [search("Europe")]))

    assert len(resolve_searches(criteria)) == 1


def test_resolved_search_is_frozen():
    resolved = ResolvedSearch(keywords="x", location="y", geo_id=1, workplace=("remote",))

    with pytest.raises(ValidationError):
        resolved.geo_id = 2


TWO_POLISH_GEO_IDS = {
    **LOCATIONS,
    "polonia": {**LOCATIONS["polonia"], "geo_id": [105072130, 105076658]},
}


def test_search_budget_exceeded():
    searches = [search("Europa"), search("Polonia"), search("España")]

    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(with_locations(TWO_POLISH_GEO_IDS, searches, max_searches=3))

    errors = info.value.errors()
    assert [tuple(e["loc"]) for e in errors] == [()]
    assert "4" in errors[0]["msg"]
    assert "3" in errors[0]["msg"]


def test_search_budget_met_passes():
    searches = [search("Europa"), search("Polonia"), search("España")]

    criteria = Criteria.model_validate(with_locations(TWO_POLISH_GEO_IDS, searches, max_searches=4))

    assert len(resolve_searches(criteria)) == 4


def template_criteria() -> Criteria:
    return Criteria.model_validate(template_data())


def test_template_declares_europe_poland_and_spain_locations():
    locations = template_criteria().locations

    assert set(locations) == {"europe", "poland", "spain"}
    assert locations["europe"].geo_id == (91000000,)
    assert set(locations["europe"].aliases) == {
        "Europa",
        "Europe",
        "EU",
        "UE",
        "Unión Europea",
        "European Union",
        "EMEA",
    }
    assert locations["poland"].geo_id == (105072130,)
    assert set(locations["poland"].aliases) == {"Polonia", "Poland", "Polska"}
    assert locations["spain"].geo_id == (105646813,)
    assert set(locations["spain"].aliases) == {"España", "Spain"}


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
        ResolvedSearch(
            keywords="Backend Python",
            location="Europe",
            geo_id=91000000,
            workplace=("remote",),
            posted_within_days=7,
        ),
        ResolvedSearch(
            keywords="FastAPI developer",
            location="Poland",
            geo_id=105072130,
            workplace=("remote",),
            posted_within_days=7,
        ),
        ResolvedSearch(
            keywords="Python PostgreSQL AWS",
            location="Spain",
            geo_id=105646813,
            workplace=("remote", "hybrid"),
            posted_within_days=7,
        ),
    ]


def test_example_template_sets_posted_within_days():
    assert template_criteria().posted_within_days == 7


def test_template_search_budget_is_three():
    criteria = template_criteria()

    assert criteria.limits.max_searches == 3
    assert len(resolve_searches(criteria)) == 3


@pytest.mark.parametrize("days", [None, 1, 7, 365, 10**9])
def test_posted_within_days_accepts_null_missing_and_positive_integers(days):
    data = with_value(("posted_within_days",), days)

    assert Criteria.model_validate(data).posted_within_days == days

    del data["posted_within_days"]
    assert Criteria.model_validate(data).posted_within_days is None


@pytest.mark.parametrize("days", [0, -1, True, False, 2.5, 7.0, "7"])
def test_posted_within_days_rejects_zero_negative_bool_and_non_integer(days):
    data = with_value(("posted_within_days",), days)

    assert ("posted_within_days",) in error_locations(data)


def test_resolve_searches_carries_posted_within_days():
    locations = {
        "europe": {"aliases": ["Europe"], "geo_id": [91000000, 105072130]},
        "spain": {"aliases": ["Spain"], "geo_id": 105646813},
    }
    data = with_locations(locations, [search("Europe"), search("Spain", keywords="fastapi")])
    data["posted_within_days"] = 3

    resolved = resolve_searches(Criteria.model_validate(data))

    assert len(resolved) == 3
    assert {item.posted_within_days for item in resolved} == {3}


def test_resolve_searches_without_posted_within_days_has_none():
    data = with_locations({"spain": {"aliases": ["Spain"], "geo_id": 105646813}}, [search("Spain")])
    data.pop("posted_within_days", None)

    resolved = resolve_searches(Criteria.model_validate(data))

    assert [item.posted_within_days for item in resolved] == [None]
