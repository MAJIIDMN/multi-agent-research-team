import json

import pytest

from researchkit.core.budget import Budget, BudgetExceeded
from researchkit.core.notes import NotesStore
from researchkit.core.registry import TRACE_SINKS
from researchkit.core.schemas import Finding, Findings, Page, Usage
from researchkit.core.trace import MemorySink, Tracer


def test_budget_blocks_the_call_after_the_cap():
    budget = Budget(max_llm_calls=2)
    budget.record(Usage(calls=1))
    budget.check()
    budget.record(Usage(calls=1))
    with pytest.raises(BudgetExceeded, match="call cap"):
        budget.check()
    assert budget.exhausted


def test_budget_cost_cap():
    budget = Budget(max_cost_usd=0.10)
    budget.record(Usage(calls=1, cost_usd=0.10))
    with pytest.raises(BudgetExceeded, match="Cost cap"):
        budget.check()


def test_unlimited_budget_never_blocks():
    budget = Budget()
    budget.record(Usage(calls=10_000, cost_usd=1e6))
    budget.check()


def _finding(url: str, quote: str, sq: str = "s1") -> Finding:
    return Finding(claim=quote, url=url, quote=quote, sub_question_id=sq)


def test_notes_dedup_same_url_and_quote_across_researchers():
    notes = NotesStore()
    assert notes.add(Findings(sub_question_id="s1", findings=[_finding("u1", "a  b")])) == 1
    assert notes.add(Findings(sub_question_id="s2", findings=[_finding("u1", "a b", "s2")])) == 0
    assert notes.add(Findings(sub_question_id="s2", findings=[_finding("u2", "a b", "s2")])) == 1
    assert [f.url for f in notes.findings] == ["u1", "u2"]


def test_query_is_claimed_once_ignoring_case_and_spacing():
    notes = NotesStore()
    assert notes.claim_query("Quokka  diet")
    assert not notes.claim_query("quokka diet")


def test_failed_pages_are_not_sources():
    notes = NotesStore()
    notes.add_page(Page(url="ok", text="x"))
    notes.add_page(Page(url="bad", error="timeout"))
    assert notes.sources == ["ok"]
    assert notes.knows_url("ok") and not notes.knows_url("bad")


def test_tracer_stamps_run_id():
    sink = MemorySink()
    Tracer("r1", [sink]).emit("planner", "end", sub_questions=3)
    assert sink.events[0].run_id == "r1"
    assert sink.events[0].attrs == {"sub_questions": 3}


def test_jsonl_sink_writes_one_line_per_event(tmp_path):
    sink = TRACE_SINKS.create({"impl": "jsonl"}, run_dir=tmp_path)
    tracer = Tracer("r1", [sink])
    tracer.emit("writer", "start")
    tracer.emit("writer", "end")
    tracer.close()
    lines = (tmp_path / "trace.jsonl").read_text().splitlines()
    assert [json.loads(line)["event"] for line in lines] == ["start", "end"]
