"""Turns token counts into dollars using `configs/pricing.yaml`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict


class Price(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: float
    output: float
    long_context_threshold: int | None = None
    long_input: float | None = None
    long_output: float | None = None

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        long = (
            self.long_context_threshold is not None and input_tokens > self.long_context_threshold
        )
        rate_in = self.long_input if long and self.long_input is not None else self.input
        rate_out = self.long_output if long and self.long_output is not None else self.output
        return (input_tokens * rate_in + output_tokens * rate_out) / 1_000_000


class PriceTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    as_of: str = ""
    models: dict[str, Price] = {}

    def cost(self, model: str, input_tokens: int, output_tokens: int) -> float | None:
        """None when the model has no price, so callers can flag the cost as unknown."""
        price = self.models.get(model)
        return None if price is None else price.cost(input_tokens, output_tokens)


@lru_cache(maxsize=8)
def load_prices(path: str) -> PriceTable:
    file = Path(path)
    if not file.exists():
        return PriceTable()
    return PriceTable.model_validate(yaml.safe_load(file.read_text(encoding="utf-8")) or {})
