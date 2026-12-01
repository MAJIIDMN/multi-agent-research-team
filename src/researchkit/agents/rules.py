"""Offline critic and writer. The critic asks for more research where coverage is thin; the writer
assembles findings into a cited report without paraphrasing them."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from researchkit.core.context import RunContext
from researchkit.core.registry import CRITICS, WRITERS, NoParams
from researchkit.core.schemas import Critique, Finding, Report, SubQuestion
from researchkit.core.text import content_tokens


class NoCritic:
    """Approves everything. The `multi_no_critic` ablation uses it."""

    async def critique(
        self, question: str, plan: list[SubQuestion], notes: list[Finding], round: int
    ) -> Critique:
        return Critique(approved=True)


class RulesCriticParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    min_findings: int = Field(1, description="Per sub-question.")
    min_sources: int = Field(1, description="Distinct URLs per sub-question.")


class RulesCritic:
    """Sends a follow-up for every sub-question below the coverage thresholds, using a rephrased
    query so the shared query dedup does not skip it."""

    def __init__(self, params: RulesCriticParams, ctx: RunContext) -> None:
        self.params = params
        self.ctx = ctx

    async def critique(
        self, question: str, plan: list[SubQuestion], notes: list[Finding], round: int
    ) -> Critique:
        issues: list[str] = []
        follow_ups: list[SubQuestion] = []
        for sq in plan:
            if sq.round != 0:
                continue
            mine = [
                f
                for f in notes
                if f.sub_question_id == sq.id or f.sub_question_id.startswith(f"{sq.id}.")
            ]
            urls = {f.url for f in mine}
            if len(mine) >= self.params.min_findings and len(urls) >= self.params.min_sources:
                continue
            issues.append(
                f"{sq.id}: {len(mine)} findings from {len(urls)} sources for '{sq.question}'"
            )
            query = self._fresh_query(sq.question)
            follow_ups.append(
                SubQuestion(
                    id=f"{sq.id}.r{round}",
                    question=sq.question,
                    objective=f"Find more independent sources for: {sq.question}",
                    boundaries=[f"Already cited: {u}" for u in sorted(urls)],
                    queries=[query],
                    round=round,
                )
            )
        self.ctx.tracer.emit("critic", "critique", round=round, issues=issues)
        return Critique(approved=not follow_ups, issues=issues, follow_ups=follow_ups)

    def _fresh_query(self, question: str) -> str:
        base = " ".join(content_tokens(question)) or question
        for suffix in ("", " details", " background", " history", " statistics"):
            if not self.ctx.notes.query_seen(base + suffix):
                return base + suffix
        return base


class ExtractiveWriter:
    """One section per sub-question, each sentence a verbatim quote with its citation."""

    def __init__(self, ctx: RunContext) -> None:
        self.ctx = ctx

    async def write(self, question: str, plan: list[SubQuestion], notes: list[Finding]) -> Report:
        citations: list[str] = []

        def cite(url: str) -> int:
            if url not in citations:
                citations.append(url)
            return citations.index(url) + 1

        lines = [f"# {question}", ""]
        roots = [sq for sq in plan if sq.round == 0] or plan
        for sq in roots:
            mine = [
                f
                for f in notes
                if f.sub_question_id == sq.id or f.sub_question_id.startswith(f"{sq.id}.")
            ]
            lines += [f"## {sq.question.rstrip('?').strip().capitalize()}", ""]
            if not mine:
                lines += ["No sourced findings for this part of the question.", ""]
                continue
            lines += [f"- {f.quote} [{cite(f.url)}]" for f in mine] + [""]
        lines += ["## Sources", ""] + [f"{i}. <{url}>" for i, url in enumerate(citations, start=1)]
        self.ctx.tracer.emit("writer", "report", citations=len(citations))
        return Report(question=question, markdown="\n".join(lines) + "\n", citations=citations)


@CRITICS.register("none")
def _none(params: NoParams, **_: Any) -> NoCritic:
    return NoCritic()


@CRITICS.register("rules", params=RulesCriticParams)
def _rules(params: RulesCriticParams, ctx: RunContext, **_: Any) -> RulesCritic:
    return RulesCritic(params, ctx)


@WRITERS.register("extractive")
def _writer(params: NoParams, ctx: RunContext, **_: Any) -> ExtractiveWriter:
    return ExtractiveWriter(ctx)
