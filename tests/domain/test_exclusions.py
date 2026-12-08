from pathlib import Path

import pytest
import yaml

from job_helper.domain.criteria import Criteria
from job_helper.domain.exclusions import find_exclusion
from job_helper.domain.models import Exclusion, JobPosting

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "criteria.example.yaml"

CRITERIA = Criteria.model_validate(yaml.safe_load(TEMPLATE.read_text(encoding="utf-8")))

BASE = {
    "job_id": "4100000001",
    "title": "Backend Python",
    "company": "Nubes Ficticias de Valencia S.L.",
    "location": "Valencia, Comunidad Valenciana, España",
    "workplace": "hybrid",
    "description": "Desarrollo de APIs con FastAPI y PostgreSQL en AWS.",
    "salary_text": None,
    "seniority": "mid-senior level",
    "contract_type": "indefinido",
    "sector": "software",
    "is_repost": False,
    "url": "https://example.com/jobs/4100000001",
}


def posting(**changes) -> JobPosting:
    return JobPosting(**{**BASE, **changes})


def test_base_posting_is_not_excluded():
    assert find_exclusion(posting(), CRITERIA) is None


@pytest.mark.parametrize(
    ("changes", "rule", "matched"),
    [
        (
            {"company": "Apuestas Ficticias del Turia S.L."},
            "companies",
            "Apuestas Ficticias del Turia S.L.",
        ),
        ({"title": "Desarrollador PHP"}, "title_keywords", "PHP"),
        ({"contract_type": "Prácticas"}, "contract_types", "prácticas"),
        ({"seniority": "Internship"}, "seniority", "internship"),
        ({"sector": "Apuestas"}, "sectors", "apuestas"),
        (
            {"description": "Mantenimiento de un monolito Laravel con FastAPI al lado."},
            "technologies",
            "Laravel",
        ),
        ({"title": "Senior Laravel Developer"}, "technologies", "Laravel"),
        ({"title": "Senior Laravel Developer", "description": None}, "technologies", "Laravel"),
        (
            {"description": "Equipo de soporte con turnos rotativos en fin de semana."},
            "description_keywords",
            "turnos rotativos",
        ),
        ({"description": "Alemán imprescindible."}, "languages", "alemán"),
    ],
    ids=[
        "companies",
        "title_keywords",
        "contract_types",
        "seniority",
        "sectors",
        "technologies-description",
        "technologies-title",
        "technologies-title-no-description",
        "description_keywords",
        "languages",
    ],
)
def test_rule_excludes(changes, rule, matched):
    assert find_exclusion(posting(**changes), CRITERIA) == Exclusion(rule=rule, matched=matched)


@pytest.mark.parametrize(
    "changes",
    [
        {"company": "Apuestas Seguras Software S.L.U."},
        {"title": "Backend Python"},
        {"contract_type": "indefinido"},
        {"seniority": "mid-senior level"},
        {"sector": "banca"},
        {"description": "Tests con PHPUnit migrados a pytest."},
        {"description": "Sin guardias ni turnos de noche."},
        {"description": "Equipo distribuido entre Valencia y Berlín. Hablamos alemán en el café."},
    ],
    ids=[
        "companies",
        "title_keywords",
        "contract_types",
        "seniority",
        "sectors",
        "technologies",
        "description_keywords",
        "languages",
    ],
)
def test_rule_does_not_exclude(changes):
    assert find_exclusion(posting(**changes), CRITERIA) is None


def test_rule_order():
    job = posting(company="Apuestas Ficticias del Turia S.L.", title="Desarrollador PHP")

    assert find_exclusion(job, CRITERIA).rule == "companies"


def test_rule_order_follows_the_table():
    job = posting(
        title="Senior Laravel Developer",
        contract_type="autónomo",
        seniority="director",
        sector="criptomonedas",
        description="Turnos rotativos. Alemán imprescindible.",
    )
    expected = [
        ("contract_types", {}),
        ("seniority", {"contract_type": "indefinido"}),
        ("sectors", {"seniority": "mid-senior level"}),
        ("technologies", {"sector": "software"}),
        ("description_keywords", {"title": "Backend Python"}),
        ("languages", {"description": "Alemán imprescindible."}),
    ]
    for rule, fix in expected:
        job = job.model_copy(update=fix)
        assert find_exclusion(job, CRITERIA).rule == rule


def test_none_fields_skip_rules():
    job = posting(description=None, contract_type=None, seniority=None, sector=None)

    assert find_exclusion(job, CRITERIA) is None


@pytest.mark.parametrize(
    ("sentence", "matched"),
    [
        ("Alemán imprescindible.", "alemán"),
        ("Fluent German required.", "german"),
        ("Backend con FastAPI. Francés nativo obligatorio para el cliente.", "francés"),
        ("Professional German for client work.", "german"),
        ("Remote, Germany (GERMAN SPEAKING).", "german"),
    ],
)
def test_required_language_excludes(sentence, matched):
    exclusion = find_exclusion(posting(description=sentence), CRITERIA)

    assert exclusion == Exclusion(rule="languages", matched=matched)


@pytest.mark.parametrize("sentence", ["Se valorará francés.", "German is a plus."])
def test_extra_language_does_not_exclude(sentence):
    assert find_exclusion(posting(description=sentence), CRITERIA) is None


@pytest.mark.parametrize(
    ("sentence", "matched"),
    [
        ("Business German needed.", "german"),
        ("German working proficiency.", "german"),
        ("French B1 level.", "french"),
        ("Italian B2.", "italian"),
        ("Alemán profesional.", "alemán"),
        ("Francés nivel alto.", "francés"),
    ],
)
def test_new_requirement_marks_exclude(sentence, matched):
    exclusion = find_exclusion(posting(description=sentence), CRITERIA)

    assert exclusion == Exclusion(rule="languages", matched=matched)


@pytest.mark.parametrize(
    "sentence",
    [
        "German speaking is a plus.",
        "Professional French is nice to have.",
        "Alemán profesional deseable.",
    ],
)
def test_new_marks_do_not_beat_extra_marks(sentence):
    assert find_exclusion(posting(description=sentence), CRITERIA) is None


def test_mixed_accepted_and_rejected_language_excludes_by_the_rejected():
    description = "English and German business level."

    assert find_exclusion(posting(description=description), CRITERIA) == Exclusion(
        rule="languages", matched="german"
    )


@pytest.mark.parametrize(
    "sentence",
    [
        "Inglés C1 imprescindible.",
        "Fluent English required.",
        "Español nativo obligatorio.",
        "Professional English.",
        "English speaking team.",
    ],
)
def test_accepted_language_never_excludes(sentence):
    assert find_exclusion(posting(description=sentence), CRITERIA) is None


@pytest.mark.parametrize(
    "sentence", ["Professional Portuguese.", "Equipo de habla portuguesa profesional."]
)
def test_accepted_portuguese_never_excludes(sentence):
    languages = CRITERIA.languages.model_copy(
        update={"accepted": ["español", "inglés", "portugués"]}
    )
    criteria = CRITERIA.model_copy(update={"languages": languages})

    assert find_exclusion(posting(description=sentence), criteria) is None


@pytest.mark.parametrize(
    "sentence",
    [
        "Speaking at conferences.",
        "Business analytics.",
        "Business English.",
        "Speaking skills.",
        "Business trips to Germany.",
        "Experience with B1 and B2 tooling.",
    ],
)
def test_marks_without_rejected_language_do_not_exclude(sentence):
    assert find_exclusion(posting(description=sentence), CRITERIA) is None


@pytest.mark.parametrize(
    "sentence", ["German code B12.", "German ticket AB1.", "French AB2 and B12."]
)
def test_level_codes_need_whole_word(sentence):
    assert find_exclusion(posting(description=sentence), CRITERIA) is None


@pytest.mark.parametrize("description", [None, ""])
def test_empty_description_does_not_exclude_by_language(description):
    assert find_exclusion(posting(description=description), CRITERIA) is None


def test_accepting_one_name_accepts_both():
    criteria = CRITERIA.model_copy(
        update={"languages": CRITERIA.languages.model_copy(update={"accepted": ["german"]})}
    )

    assert find_exclusion(posting(description="Alemán imprescindible."), criteria) is None
    assert find_exclusion(posting(description="Fluent English required."), criteria) == Exclusion(
        rule="languages", matched="english"
    )


@pytest.mark.parametrize(
    "sentence",
    ["Alemán imprescindible, nativo valorable.", "German required, French is a plus."],
)
def test_requirement_and_extra_in_same_sentence_does_not_exclude(sentence):
    assert find_exclusion(posting(description=sentence), CRITERIA) is None


def test_extra_in_another_sentence_does_not_save_the_requirement():
    description = "Alemán imprescindible. Se valorará experiencia en AWS."

    assert find_exclusion(posting(description=description), CRITERIA) == Exclusion(
        rule="languages", matched="alemán"
    )


def test_none_description_skips_description_rules():
    job = posting(title="Backend Python", description=None)

    assert find_exclusion(job, CRITERIA) is None


def test_none_description_still_checks_technologies_in_title():
    job = posting(title="Backend Python con WordPress", description=None)

    assert find_exclusion(job, CRITERIA) == Exclusion(rule="technologies", matched="WordPress")


def criteria_with(field: str, entries: list) -> Criteria:
    data = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    data["exclusions"] = {field: entries}
    return Criteria.model_validate(data)


def test_group_synonym_excludes_with_first_term():
    criteria = criteria_with("title_keywords", ["PHP", ["prácticas", "internship", "intern"]])

    result = find_exclusion(posting(title="Python Internship"), criteria)

    assert result == Exclusion(rule="title_keywords", matched="prácticas")


def test_group_without_variant_does_not_exclude():
    criteria = criteria_with("description_keywords", [["guardias 24/7", "on-call 24/7"]])

    result = find_exclusion(posting(description="Equipo con horario de oficina."), criteria)

    assert result is None


def test_group_matches_whole_words_only():
    criteria = criteria_with("title_keywords", [["prácticas", "internship", "intern"]])

    assert find_exclusion(posting(title="Internal Tools Developer"), criteria) is None


def test_group_with_repeated_terms_reports_first_term():
    criteria = criteria_with("title_keywords", [["intern", "intern", "internship"]])

    result = find_exclusion(posting(title="Python Internship"), criteria)

    assert result == Exclusion(rule="title_keywords", matched="intern")


def with_minimum(minimum: int | None) -> Criteria:
    exclusions = CRITERIA.exclusions.model_copy(update={"min_employees": minimum})
    return CRITERIA.model_copy(update={"exclusions": exclusions})


@pytest.mark.parametrize(
    ("employee_range", "excluded"),
    [
        ("11-50", False),
        ("51-200", False),
        ("10,001+", False),
        ("50", False),
        ("1,001-5,000", False),
        ("2-10", True),
        ("10", True),
        ("1-10", True),
        ("49", True),
        ("texto ilegible", False),
        ("a-b", False),
        ("", False),
        ("+", False),
    ],
)
def test_min_employees_by_range_maximum(employee_range, excluded):
    result = find_exclusion(posting(employee_range=employee_range), with_minimum(50))

    if excluded:
        assert result == Exclusion(rule="min_employees", matched=employee_range)
    else:
        assert result is None


def test_min_employees_thousands_comma_is_read_as_one_number():
    assert find_exclusion(posting(employee_range="1,001-5,000"), with_minimum(5001)).rule == (
        "min_employees"
    )
    assert find_exclusion(posting(employee_range="1,001-5,000"), with_minimum(5000)) is None


def test_min_employees_open_ended_range_is_never_excluded():
    assert find_exclusion(posting(employee_range="10,001+"), with_minimum(1_000_000)) is None


@pytest.mark.parametrize(
    ("changes", "minimum"),
    [
        ({"employee_range": None}, 50),
        ({"employee_range": "2-10"}, None),
        ({}, 50),
    ],
    ids=["without-range", "without-rule", "card-phase-posting"],
)
def test_min_employees_skipped_without_range_or_rule(changes, minimum):
    assert find_exclusion(posting(**changes), with_minimum(minimum)) is None


def test_min_employees_runs_after_sectors_and_before_technologies():
    job = posting(sector="Apuestas", employee_range="2-10")
    assert find_exclusion(job, with_minimum(50)).rule == "sectors"

    job = posting(
        employee_range="2-10",
        description="Mantenimiento de un monolito Laravel con FastAPI al lado.",
    )
    assert find_exclusion(job, with_minimum(50)) == Exclusion(rule="min_employees", matched="2-10")
    assert find_exclusion(job, with_minimum(None)).rule == "technologies"


@pytest.mark.parametrize(
    ("description", "rule"),
    [
        ("Equipo de soporte con turnos rotativos en fin de semana.", "description_keywords"),
        ("Alemán imprescindible.", "languages"),
    ],
    ids=["description_keywords", "languages"],
)
def test_min_employees_runs_before_description_and_language_rules(description, rule):
    job = posting(employee_range="2-10", description=description)

    assert find_exclusion(job, with_minimum(50)) == Exclusion(rule="min_employees", matched="2-10")
    assert find_exclusion(job, with_minimum(None)).rule == rule


def test_nine_rules_fire_in_order_as_each_is_cleared():
    tech = "Mantenimiento de un monolito FastAPI."
    shifts = "Turnos rotativos."
    german = "Alemán imprescindible."
    job = posting(
        company="Apuestas Ficticias del Turia S.L.",
        title="Desarrollador PHP",
        contract_type="prácticas",
        seniority="internship",
        sector="apuestas",
        employee_range="2-10",
        description=f"Mantenimiento de un monolito Laravel. {shifts} {german}",
    )
    expected = [
        ("companies", "Apuestas Ficticias del Turia S.L."),
        ("title_keywords", "PHP"),
        ("contract_types", "prácticas"),
        ("seniority", "internship"),
        ("sectors", "apuestas"),
        ("min_employees", "2-10"),
        ("technologies", "Laravel"),
        ("description_keywords", "turnos rotativos"),
        ("languages", "alemán"),
    ]
    clears = [
        {"company": BASE["company"]},
        {"title": "Backend Python"},
        {"contract_type": BASE["contract_type"]},
        {"seniority": BASE["seniority"]},
        {"sector": BASE["sector"]},
        {"employee_range": None},
        {"description": f"{tech} {shifts} {german}"},
        {"description": f"{tech} {german}"},
        {"description": tech},
    ]

    for (rule, matched), clear in zip(expected, clears, strict=True):
        assert find_exclusion(job, with_minimum(50)) == Exclusion(rule=rule, matched=matched)
        job = job.model_copy(update=clear)

    assert find_exclusion(job, with_minimum(50)) is None
