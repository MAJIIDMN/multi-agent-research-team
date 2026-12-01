"""The seams of the kit. Each Protocol has several adapters, chosen by `impl:` in YAML.

Adapters receive their dependencies (LLM, tools, notes, budget, tracer) at construction through a
`RunContext`, so the methods below carry only the data that changes per call.
"""

from __future__ import annotations

from typing import Protocol, TypeVar

from pydantic import BaseModel

from researchkit.core.schemas import (
    Critique,
    Finding,
    Findings,
    Judgement,
    Page,
    Report,
    RunResult,
    SearchHit,
    SubQuestion,
    TraceEvent,
    Usage,
)

T = TypeVar("T", bound=BaseModel)


class SearchProvider(Protocol):
    async def search(self, query: str, k: int) -> list[SearchHit]: ...


class Fetcher(Protocol):
    """Returns `Page(error=...)` instead of raising on network or extraction failures."""

    async def fetch(self, url: str) -> Page: ...


class LLMClient(Protocol):
    model: str

    async def generate_structured(
        self, system: str, user: str, schema: type[T]
    ) -> tuple[T, Usage]: ...


class Planner(Protocol):
    async def plan(self, question: str) -> list[SubQuestion]: ...


class Researcher(Protocol):
    """Must not raise for ordinary failures: return `Findings(error=...)`."""

    async def research(self, task: SubQuestion) -> Findings: ...


class Critic(Protocol):
    """`round` starts at 1. Returning follow-ups asks the orchestrator for another research round."""

    async def critique(
        self, question: str, plan: list[SubQuestion], notes: list[Finding], round: int
    ) -> Critique: ...


class Writer(Protocol):
    """May cite only URLs present in `notes`; the orchestrator rejects any other URL."""

    async def write(
        self, question: str, plan: list[SubQuestion], notes: list[Finding]
    ) -> Report: ...


class Judge(Protocol):
    """Eval only: scores a report against rubric criteria (name -> description)."""

    async def judge(self, question: str, report: Report, rubric: dict[str, str]) -> Judgement: ...


class TraceSink(Protocol):
    def emit(self, event: TraceEvent) -> None: ...
    def close(self) -> None: ...


class Orchestrator(Protocol):
    async def run(self, question: str) -> RunResult: ...
