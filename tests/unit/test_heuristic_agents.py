import pytest

from researchkit.core.registry import PLANNERS, RESEARCHERS
from researchkit.core.schemas import SubQuestion

pytestmark = pytest.mark.anyio


async def test_planner_splits_clauses_and_sets_boundaries(make_ctx):
    planner = PLANNERS.create({"impl": "heuristic"}, ctx=make_ctx())
    plan = await planner.plan(
        "How did kelp farming change the economy, and how did the tern colony recover?"
    )
    assert [s.id for s in plan] == ["s1", "s2"]
    assert "kelp" in plan[0].question and "tern" in plan[1].question
    assert plan[0].boundaries and plan[0].queries[-1].startswith("How did kelp")


async def test_planner_respects_max_researchers(make_ctx):
    planner = PLANNERS.create({"impl": "heuristic"}, ctx=make_ctx(budget={"max_researchers": 1}))
    assert len(await planner.plan("kelp farms; tidal energy; tern colony")) == 1


async def test_planner_falls_back_to_whole_question(make_ctx):
    plan = await PLANNERS.create({"impl": "heuristic"}, ctx=make_ctx()).plan("Energy?")
    assert [s.question for s in plan] == ["Energy?"]


async def test_extractive_researcher_quotes_sources_verbatim(make_ctx):
    ctx = make_ctx()
    researcher = RESEARCHERS.create({"impl": "extractive"}, ctx=ctx)
    task = SubQuestion(
        id="s1", question="tidal energy plant capacity", queries=["tidal energy plant"]
    )
    result = await researcher.research(task)
    assert result.error is None and result.findings
    for f in result.findings:
        assert f.quote in ctx.notes.page(f.url).text
    assert any("6 megawatts" in f.quote for f in result.findings)


async def test_researcher_stops_cleanly_at_tool_limit(make_ctx):
    ctx = make_ctx(budget={"max_tool_calls_per_researcher": 1})
    task = SubQuestion(id="s1", question="kelp farming storm damage", queries=["kelp farming"])
    result = await RESEARCHERS.create({"impl": "extractive"}, ctx=ctx).research(task)
    assert result.error is None
    assert result.findings == []
    assert any(e.event == "tool.limit" for e in ctx.sink.events)
