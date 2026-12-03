from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from job_helper.application.results import RunWarning, SearchResult
from job_helper.domain.criteria import Criteria, resolve_searches
from job_helper.domain.models import CompanySignals, JobPosting, SubScores
from job_helper.infrastructure.daily_graph import build_daily_graph, run_daily_graph
from job_helper.infrastructure.shortlist_files import MarkdownShortlistWriter
from job_helper.shared.errors import (
    ErrorDetail,
    InvalidScoreError,
    LimitReachedError,
    PageStructureError,
    ScorerUnavailableError,
)

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "criteria.example.yaml"
_BASE = Criteria.model_validate(yaml.safe_load(TEMPLATE.read_text(encoding="utf-8")))
CRITERIA = _BASE.model_copy(update={"searches": _BASE.searches[:1]})
TWO_SEARCHES = _BASE.model_copy(update={"searches": _BASE.searches[:2]})
RUN_AT = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)
GRAPH_NODES = ["search", "dedupe", "card_filter", "open_jobs", "company", "score", "write"]


def card(job_id: str, **changes) -> JobPosting:
    values = {
        "job_id": job_id,
        "title": f"Backend Python {job_id}",
        "company": "Nubes Ficticias de Valencia S.L.",
        "location": "Valencia, España",
        "workplace": "remote",
        "is_repost": False,
        "url": f"https://example.com/jobs/{job_id}",
    }
    return JobPosting(**{**values, **changes})


class FakeSource:
    def __init__(
        self,
        cards,
        *,
        open_limit_at=None,
        company_limit_at=None,
        descriptions=None,
        results=None,
        broken_jobs=(),
        broken_companies=(),
    ):
        self.cards = cards
        self.results = list(results) if results is not None else None
        self.broken_jobs = set(broken_jobs)
        self.broken_companies = set(broken_companies)
        self.open_limit_at = open_limit_at
        self.company_limit_at = company_limit_at
        self.descriptions = descriptions or {}
        self.opened: list[str] = []
        self.company_calls: list[str] = []
        self.events: list[str] = []

    def search(self, search):
        self.events.append("search")
        if self.results is not None:
            return self.results.pop(0)
        return SearchResult(cards=tuple(self.cards), skipped=())

    def open_job(self, posting):
        self.events.append("open")
        if posting.job_id == self.open_limit_at:
            raise LimitReachedError("max_jobs_opened", 1)
        if posting.job_id in self.broken_jobs:
            raise PageStructureError("detalle de la oferta", ["description"])
        self.opened.append(posting.job_id)
        description = self.descriptions.get(posting.job_id, "Descripción de la oferta")
        return posting.model_copy(update={"description": description, "salary_text": "50k"})

    def company_signals(self, posting):
        self.events.append("company")
        self.company_calls.append(posting.job_id)
        if posting.job_id == self.company_limit_at:
            raise LimitReachedError("max_company_pages", 1)
        if posting.job_id in self.broken_companies:
            raise PageStructureError("página de empresa", ["name"])
        return CompanySignals(verified=True)


class FakeScorer:
    def __init__(self, *, invalid=(), unavailable_at=None, values=None):
        self.invalid = set(invalid)
        self.unavailable_at = unavailable_at
        self.values = values or {}
        self.calls: list[tuple[str, CompanySignals]] = []

    def score(self, posting, signals, profile, criteria):
        self.calls.append((posting.job_id, signals))
        if posting.job_id == self.unavailable_at:
            raise ScorerUnavailableError("http://x", "m", "caído")
        if posting.job_id in self.invalid:
            raise InvalidScoreError(posting.job_id, [ErrorDetail(field="job_id", message="mal")])
        grade = self.values.get(posting.job_id, 8)
        return SubScores(
            stack=grade,
            seniority=grade,
            workplace_location=grade,
            salary=grade,
            company_trust=grade,
            company_size=grade,
            reasons={"stack": "encaja"},
        )


class FakeWriter:
    def __init__(self):
        self.results = []

    def write(self, result):
        self.results.append(result)


class MemoryStore:
    def __init__(self, seen=()):
        self.seen = set(seen)
        self.records = {}

    def is_seen(self, job_id):
        return job_id in self.seen or job_id in self.records

    def record(self, job_id, *, score, excluded_rule, seen_at):
        self.records[job_id] = (score, excluded_rule, seen_at)


def run(source, scorer=None, writer=None, store=None, criteria=CRITERIA):
    store = store if store is not None else MemoryStore()
    writer = writer if writer is not None else FakeWriter()
    scorer = scorer if scorer is not None else FakeScorer()
    result = run_daily_graph(
        source=source,
        store=store,
        scorer=scorer,
        writer=writer,
        criteria=criteria,
        profile="perfil",
        run_at=RUN_AT,
    )
    return result, store, writer, scorer


def test_graph_has_seven_nodes_in_order():
    graph = build_daily_graph(
        source=FakeSource([]),
        store=MemoryStore(),
        scorer=FakeScorer(),
        writer=FakeWriter(),
        criteria=CRITERIA,
        profile="perfil",
        run_at=RUN_AT,
    )
    drawable = graph.get_graph()
    assert [n for n in drawable.nodes if not n.startswith("__")] == GRAPH_NODES
    edges = {(e.source, e.target) for e in drawable.edges}
    chain = ["__start__", *GRAPH_NODES, "__end__"]
    assert edges == set(zip(chain, chain[1:], strict=False))


def test_run_returns_result_and_writes_once():
    source = FakeSource([card("1"), card("2")])
    result, store, writer, scorer = run(source)

    assert writer.results == [result]
    assert [e.job_id for e in result.top] == ["1", "2"]
    assert result.opened == 2
    assert result.limits_reached == ()
    assert result.score_errors == ()
    assert set(store.records) == {"1", "2"}
    assert store.records["1"][0] == pytest.approx(80.0)
    assert store.records["1"][1] is None
    assert [call[0] for call in scorer.calls] == ["1", "2"]
    assert scorer.calls[0][1] == CompanySignals(verified=True)
    first_company = source.events.index("company")
    assert "open" in source.events[:first_company]
    assert source.events[0] == "search"


def test_seen_and_duplicate_cards_are_not_opened():
    source = FakeSource([card("1"), card("1"), card("2")])
    result, store, _, _ = run(source, store=MemoryStore(seen={"2"}))

    assert source.opened == ["1"]
    assert result.already_seen == 1
    assert result.duplicates == 1


def test_card_discard_is_not_opened():
    source = FakeSource([card("1", title="Desarrollador PHP"), card("2")])
    result, store, _, scorer = run(source)

    assert source.opened == ["2"]
    assert source.company_calls == ["2"]
    assert [c[0] for c in scorer.calls] == ["2"]
    assert [(d.job_id, d.phase) for d in result.discards] == [("1", "card")]
    assert store.records["1"][0] is None
    assert store.records["1"][1] == result.discards[0].rule


def test_full_discard_skips_company():
    source = FakeSource([card("1"), card("2")], descriptions={"1": "Turnos rotativos y más"})
    result, store, _, scorer = run(source)

    assert source.opened == ["1", "2"]
    assert source.company_calls == ["2"]
    assert [c[0] for c in scorer.calls] == ["2"]
    assert [(d.job_id, d.phase) for d in result.discards] == [("1", "full")]
    assert result.opened == 1
    assert store.records["1"][1] == result.discards[0].rule


def test_job_limit_keeps_opened():
    source = FakeSource([card("1"), card("2"), card("3")], open_limit_at="2")
    result, store, _, scorer = run(source)

    assert source.opened == ["1"]
    assert result.limits_reached == ("max_jobs_opened",)
    assert [e.job_id for e in result.top] == ["1"]
    assert [c[0] for c in scorer.calls] == ["1"]
    assert set(store.records) == {"1"}


def test_unopened_cards_are_not_recorded():
    source = FakeSource([card("1"), card("2"), card("3")], open_limit_at="2")
    _, store, _, _ = run(source)

    assert "2" not in store.records
    assert "3" not in store.records


def test_company_limit_scores_without_signals():
    source = FakeSource([card("1"), card("2"), card("3")], company_limit_at="2")
    result, store, _, scorer = run(source)

    assert source.company_calls == ["1", "2"]
    assert result.limits_reached == ("max_company_pages",)
    assert [c[0] for c in scorer.calls] == ["1", "2", "3"]
    assert scorer.calls[0][1] == CompanySignals(verified=True)
    assert scorer.calls[1][1] == CompanySignals()
    assert scorer.calls[2][1] == CompanySignals()
    assert len(result.top) == 3
    assert set(store.records) == {"1", "2", "3"}


def test_invalid_score_is_reported_not_recorded():
    source = FakeSource([card("1"), card("2")])
    scorer = FakeScorer(invalid={"1"})
    result, store, writer, _ = run(source, scorer=scorer)

    assert [(f.job_id, f.code) for f in result.score_errors] == [("1", "INVALID_SCORE")]
    assert [e.job_id for e in result.top] == ["2"]
    assert "1" not in store.records
    assert "2" in store.records
    assert writer.results == [result]


def test_scorer_unavailable_propagates():
    source = FakeSource([card("1"), card("2")])
    scorer = FakeScorer(unavailable_at="2")
    writer = FakeWriter()

    with pytest.raises(ScorerUnavailableError):
        run(source, scorer=scorer, writer=writer)

    assert writer.results == []


def test_no_candidates_writes_empty_top():
    result, _, writer, scorer = run(FakeSource([card("1", title="Desarrollador PHP")]))

    assert result.top == ()
    assert result.opened == 0
    assert result.min_score == CRITERIA.thresholds.min_score
    assert scorer.calls == []
    assert writer.results == [result]


def test_limit_listed_once():
    source = FakeSource([card("1"), card("2")], open_limit_at="1", company_limit_at="1")
    result, _, _, _ = run(source)
    assert result.limits_reached == ("max_jobs_opened",)

    source = FakeSource([card("1"), card("2")], company_limit_at="1")
    result, _, _, _ = run(source)
    assert result.limits_reached == ("max_company_pages",)


def test_fewer_than_top_n_gives_shorter_list():
    source = FakeSource([card("1"), card("2"), card("3")])
    scorer = FakeScorer(values={"2": 2})
    result, _, _, _ = run(source, scorer=scorer)

    assert CRITERIA.thresholds.top_n == 5
    assert [e.job_id for e in result.top] == ["1", "3"]


def test_second_run_same_day_appends_section(tmp_path):
    directory = tmp_path / "shortlists"
    writer = MarkdownShortlistWriter(directory)
    for hour, job_id in ((9, "1"), (14, "2")):
        run_at = datetime(2026, 12, 2, hour, 15, tzinfo=UTC)
        run_daily_graph(
            source=FakeSource([card(job_id)]),
            store=MemoryStore(),
            scorer=FakeScorer(),
            writer=writer,
            criteria=CRITERIA,
            profile="perfil",
            run_at=run_at,
        )

    text = (directory / "2026-12-02.md").read_text(encoding="utf-8")
    assert text.count("# Shortlist 2026-12-02") == 1
    assert "## 09:15" in text
    assert "## 14:15" in text
    assert text.index("## 09:15") < text.index("## 14:15")
    assert "Backend Python 1" in text
    assert "Backend Python 2" in text


def test_empty_search_adds_warning_and_day_continues():
    first = resolve_searches(TWO_SEARCHES)[0].keywords
    source = FakeSource(
        [],
        results=[
            SearchResult(cards=(), skipped=()),
            SearchResult(cards=(card("1"),), skipped=()),
        ],
    )
    result, _, writer, _ = run(source, criteria=TWO_SEARCHES)

    assert [(w.kind, w.missing) for w in result.warnings] == [("empty_search", ())]
    assert result.warnings[0].subject == first
    assert [e.job_id for e in result.top] == ["1"]
    assert writer.results == [result]


def test_all_searches_empty_raises_page_structure():
    source = FakeSource([])
    writer = FakeWriter()
    store = MemoryStore()

    with pytest.raises(PageStructureError) as raised:
        run(source, writer=writer, store=store)

    assert raised.value.code == "PAGE_STRUCTURE"
    assert [d.field for d in raised.value.details] == ["cards"]
    assert writer.results == []
    assert store.records == {}
    assert source.opened == []


def test_broken_job_is_skipped_with_warning():
    source = FakeSource([card("1"), card("2")], broken_jobs={"1"})
    result, store, writer, scorer = run(source)

    assert [(w.kind, w.subject, w.missing) for w in result.warnings] == [
        ("skipped_job", "Backend Python 1 (1)", ("description",))
    ]
    assert result.opened == 1
    assert [e.job_id for e in result.top] == ["2"]
    assert set(store.records) == {"2"}
    assert [c[0] for c in scorer.calls] == ["2"]
    assert writer.results == [result]


def test_limit_reached_is_not_a_broken_job():
    source = FakeSource([card("1"), card("2"), card("3")], broken_jobs={"1"}, open_limit_at="3")
    result, _, _, _ = run(source)

    assert result.limits_reached == ("max_jobs_opened",)
    assert [w.kind for w in result.warnings] == ["skipped_job"]
    assert [e.job_id for e in result.top] == ["2"]


def test_limit_after_only_broken_jobs_still_raises_page_structure():
    source = FakeSource([card("1"), card("2")], broken_jobs={"1"}, open_limit_at="2")

    with pytest.raises(PageStructureError):
        run(source)


def test_all_opened_jobs_broken_raises_page_structure():
    source = FakeSource([card("1"), card("2")], broken_jobs={"1", "2"})
    writer = FakeWriter()
    store = MemoryStore()

    with pytest.raises(PageStructureError) as raised:
        run(source, writer=writer, store=store)

    assert raised.value.code == "PAGE_STRUCTURE"
    assert [d.field for d in raised.value.details] == ["description"]
    assert writer.results == []
    assert store.records == {}


def test_unreadable_company_scores_without_signals():
    source = FakeSource([card("1"), card("2")], broken_companies={"1"})
    result, store, _, scorer = run(source)

    assert source.company_calls == ["1", "2"]
    assert scorer.calls[0] == ("1", CompanySignals())
    assert scorer.calls[1] == ("2", CompanySignals(verified=True))
    assert [(w.kind, w.subject, w.missing) for w in result.warnings] == [
        ("company_unreadable", "Backend Python 1 (1)", ("name",))
    ]
    assert [e.job_id for e in result.top] == ["1", "2"]
    assert set(store.records) == {"1", "2"}


def test_no_company_readable_does_not_stop_day():
    source = FakeSource([card("1"), card("2")], broken_companies={"1", "2"})
    result, _, writer, scorer = run(source)

    assert [w.kind for w in result.warnings] == ["company_unreadable"] * 2
    assert [c[1] for c in scorer.calls] == [CompanySignals(), CompanySignals()]
    assert len(result.top) == 2
    assert writer.results == [result]


def test_skipped_cards_from_source_reach_result_warnings():
    skipped = RunWarning("skipped_card", "python", ("title",))
    source = FakeSource([], results=[SearchResult(cards=(card("1"),), skipped=(skipped,))])
    result, _, _, _ = run(source)

    assert result.warnings == (skipped,)
