import json

import pytest

from researchkit.config import load_config
from researchkit.runtime import build_context, run_question

pytestmark = pytest.mark.anyio

QUESTION = "How did kelp farming change the economy, and how did the tern colony recover?"


def _ctx(tmp_path, path, *overrides):
    cfg = load_config(path, [f"runs_dir={tmp_path}", *overrides])
    return build_context(cfg, run_id="t")


@pytest.mark.parametrize(
    "path",
    [
        "configs/systems/multi.yaml",
        "configs/systems/multi_no_critic.yaml",
        "configs/systems/single.yaml",
    ],
)
async def test_every_system_produces_a_validly_cited_report(tmp_path, path):
    result = await run_question(QUESTION, _ctx(tmp_path, path))
    assert result.report.citations, result.errors
    assert result.report.invalid_citations == []
    assert result.errors == []
    for finding in result.notes:
        assert finding.url in result.sources


async def test_multi_agent_plans_one_researcher_per_clause_in_parallel(tmp_path):
    result = await run_question(QUESTION, _ctx(tmp_path, "configs/systems/multi.yaml"))
    roots = [s for s in result.plan if s.round == 0]
    assert len(roots) == 2
    assert "## How did kelp farming change the economy" in result.report.markdown


async def test_critic_rounds_are_bounded(tmp_path):
    ctx = _ctx(
        tmp_path,
        "configs/systems/multi.yaml",
        "critic.min_sources=99",
        "budget.max_critic_rounds=2",
    )
    result = await run_question(QUESTION, ctx)
    assert len(result.critiques) == 2
    assert all(not c.approved for c in result.critiques)
    assert max(s.round for s in result.plan) == 2


async def test_jsonl_trace_records_the_whole_run(tmp_path):
    ctx = _ctx(tmp_path, "configs/systems/multi.yaml", "trace.impl=jsonl")
    await run_question(QUESTION, ctx)
    events = [
        json.loads(line) for line in (tmp_path / "t" / "trace.jsonl").read_text().splitlines()
    ]
    agents = {e["agent"] for e in events}
    assert {
        "orchestrator",
        "planner",
        "researcher[s1]",
        "researcher[s2]",
        "critic",
        "writer",
    } <= agents
    assert events[0]["event"] == "start" and events[-1]["event"] == "end"


async def test_failing_researcher_is_reported_not_fatal(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, "configs/systems/multi.yaml")
    from researchkit.orchestrators import Pipeline

    pipeline = Pipeline(ctx)
    original = pipeline.researcher.research

    async def flaky(task):
        if task.id == "s1":
            raise RuntimeError("search provider down")
        return await original(task)

    monkeypatch.setattr(pipeline.researcher, "research", flaky)
    result = await pipeline.run(QUESTION)
    assert any("search provider down" in e for e in result.errors)
    assert result.report.citations
