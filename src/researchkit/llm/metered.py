"""Wraps any LLM client with the run's budget, concurrency cap, cost accounting and tracing."""

from __future__ import annotations

import asyncio
from typing import TypeVar

from pydantic import BaseModel

from researchkit.core.budget import Budget
from researchkit.core.schemas import Usage
from researchkit.core.stages import LLMClient
from researchkit.core.trace import Tracer
from researchkit.llm.pricing import PriceTable

T = TypeVar("T", bound=BaseModel)


class MeteredLLM:
    def __init__(
        self,
        client: LLMClient,
        budget: Budget,
        tracer: Tracer,
        prices: PriceTable,
        concurrency: int = 4,
    ) -> None:
        self.client = client
        self.budget = budget
        self.tracer = tracer
        self.prices = prices
        self._sem = asyncio.Semaphore(concurrency)

    def for_agent(self, agent: str) -> AgentLLM:
        return AgentLLM(self, agent)


class AgentLLM:
    """The view one agent gets: an `LLMClient` whose calls are traced under the agent's name."""

    def __init__(self, metered: MeteredLLM, agent: str) -> None:
        self._m = metered
        self.agent = agent
        self.model = metered.client.model

    async def generate_structured(self, system: str, user: str, schema: type[T]) -> tuple[T, Usage]:
        m = self._m
        async with m._sem:
            # Checked inside the semaphore so queued calls see spending from calls that just ran.
            m.budget.check()
            obj, usage = await m.client.generate_structured(system, user, schema)
        cost = m.prices.cost(self.model, usage.input_tokens, usage.output_tokens)
        usage = usage.model_copy(update={"cost_usd": cost or 0.0})
        m.budget.record(usage)
        m.tracer.emit(
            self.agent,
            "llm",
            **{
                "gen_ai.request.model": self.model,
                "gen_ai.usage.input_tokens": usage.input_tokens,
                "gen_ai.usage.output_tokens": usage.output_tokens,
                "cost_usd": usage.cost_usd,
                "cost_known": cost is not None,
                "schema": schema.__name__,
            },
        )
        return obj, usage
