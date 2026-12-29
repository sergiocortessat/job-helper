from job_helper.domain.evidence import is_cited, squash_spaces

OFFER = "Construirás APIs con FastAPI\ny PostgreSQL.  Salario 40.000 EUR"


def test_squash_spaces_lowercases_and_collapses_spaces():
    assert squash_spaces("  Hola \n\t MUNDO  ") == "hola mundo"


def test_is_cited_normalizes():
    assert is_cited("FASTAPI y   postgresql", OFFER)
    assert is_cited("apis con fastapi", OFFER)


def test_is_cited_rejects_empty_and_absent():
    assert not is_cited(None, OFFER)
    assert not is_cited("", OFFER)
    assert not is_cited("   ", OFFER)
    assert not is_cited("Django", OFFER)


def test_subscores_without_mark_means_no_uncited_note():
    from job_helper.domain.models import SubScores

    scores = SubScores(stack=1, seniority=1, workplace_location=1, salary=None, company_size=1)

    assert scores.uncited == ()
