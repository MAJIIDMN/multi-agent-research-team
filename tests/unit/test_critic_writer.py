import pytest

from researchkit.core.citations import validate_report
from researchkit.core.registry import CRITICS, WRITERS
from researchkit.core.schemas import Finding, Page, Report, SubQuestion

pytestmark = pytest.mark.anyio

PLAN = [SubQuestion(id="s1", question="kelp output"), SubQuestion(id="s2", question="tern numbers")]


def _f(sq, url, quote="q"):
    return Finding(claim=quote, url=url, quote=quote, sub_question_id=sq)


async def test_rules_critic_follows_up_on_uncovered_sub_questions(make_ctx):
    critic = CRITICS.create({"impl": "rules"}, ctx=make_ctx())
    result = await critic.critique("q", PLAN, [_f("s1", "u1")], round=1)
    assert not result.approved
    assert [s.id for s in result.follow_ups] == ["s2.r1"]
    assert result.follow_ups[0].queries == ["tern numbers"]


async def test_rules_critic_avoids_queries_that_already_ran(make_ctx):
    ctx = make_ctx()
    ctx.notes.claim_query("tern numbers")
    result = await CRITICS.create({"impl": "rules"}, ctx=ctx).critique(
        "q", PLAN, [_f("s1", "u1")], 1
    )
    assert result.follow_ups[0].queries == ["tern numbers details"]


async def test_rules_critic_counts_follow_up_findings_toward_parent(make_ctx):
    critic = CRITICS.create({"impl": "rules", "min_sources": 2}, ctx=make_ctx())
    notes = [_f("s1", "u1"), _f("s1.r1", "u2"), _f("s2", "u3"), _f("s2", "u4")]
    assert (await critic.critique("q", PLAN, notes, round=2)).approved


async def test_none_critic_always_approves():
    assert (await CRITICS.create({"impl": "none"}).critique("q", PLAN, [], 1)).approved


async def test_extractive_writer_numbers_citations_once_per_url(make_ctx):
    writer = WRITERS.create({"impl": "extractive"}, ctx=make_ctx())
    report = await writer.write(
        "Q?", PLAN, [_f("s1", "u1", "a"), _f("s1", "u1", "b"), _f("s2", "u2", "c")]
    )
    assert report.citations == ["u1", "u2"]
    assert "- a [1]" in report.markdown and "- c [2]" in report.markdown
    assert "2. <u2>" in report.markdown


async def test_writer_marks_parts_without_findings(make_ctx):
    report = await WRITERS.create({"impl": "extractive"}, ctx=make_ctx()).write(
        "Q", PLAN, [_f("s1", "u1")]
    )
    assert "No sourced findings" in report.markdown


def test_validate_report_flags_unknown_urls_and_dangling_markers(make_ctx):
    notes = make_ctx().notes
    notes.add_page(Page(url="known", text="t"))
    report = Report(question="q", markdown="a [1] b [2] c [3]", citations=["known", "invented"])
    assert validate_report(report, notes).invalid_citations == [
        "invented",
        "[3] (no such citation)",
    ]
