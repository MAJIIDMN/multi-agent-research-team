"""Run-wide spending caps, checked before every LLM call rather than after the money is gone."""

from __future__ import annotations

from researchkit.core.schemas import Usage


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self, max_llm_calls: int | None = None, max_cost_usd: float | None = None):
        self.max_llm_calls = max_llm_calls
        self.max_cost_usd = max_cost_usd
        self.usage = Usage()

    def check(self) -> None:
        if self.max_llm_calls is not None and self.usage.calls >= self.max_llm_calls:
            raise BudgetExceeded(f"LLM call cap reached ({self.max_llm_calls})")
        if self.max_cost_usd is not None and self.usage.cost_usd >= self.max_cost_usd:
            raise BudgetExceeded(
                f"Cost cap reached (${self.usage.cost_usd:.4f} of ${self.max_cost_usd:.4f})"
            )

    def record(self, usage: Usage) -> None:
        self.usage = self.usage + usage

    @property
    def exhausted(self) -> bool:
        try:
            self.check()
        except BudgetExceeded:
            return True
        return False
