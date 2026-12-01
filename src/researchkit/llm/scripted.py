"""A fake LLM that replays canned structured responses, for tests and offline demos."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from researchkit.core.registry import LLM_CLIENTS
from researchkit.core.schemas import Usage

T = TypeVar("T", bound=BaseModel)


class ScriptedParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = "scripted"
    responses: dict[str, list[dict[str, Any]]] = Field(
        default_factory=dict, description="Schema class name -> responses, replayed in order."
    )


class ScriptedLLM:
    """Usage is estimated at four characters per token so budgets and cost paths get exercised."""

    def __init__(self, model: str = "scripted", responses: dict[str, list[dict]] | None = None):
        self.model = model
        self._queues: dict[str, deque] = defaultdict(deque)
        self.calls: list[tuple[str, str, str]] = []
        for name, items in (responses or {}).items():
            self._queues[name].extend(items)

    def add(self, schema: type[BaseModel] | str, *responses: dict[str, Any]) -> None:
        name = schema if isinstance(schema, str) else schema.__name__
        self._queues[name].extend(responses)

    async def generate_structured(self, system: str, user: str, schema: type[T]) -> tuple[T, Usage]:
        self.calls.append((schema.__name__, system, user))
        queue = self._queues[schema.__name__]
        if not queue:
            raise LookupError(f"ScriptedLLM has no response left for {schema.__name__}")
        obj = schema.model_validate(queue.popleft())
        usage = Usage(
            calls=1,
            input_tokens=(len(system) + len(user)) // 4,
            output_tokens=len(obj.model_dump_json()) // 4,
        )
        return obj, usage


@LLM_CLIENTS.register("scripted", params=ScriptedParams)
def _scripted(params: ScriptedParams, **_: Any) -> ScriptedLLM:
    return ScriptedLLM(params.model, params.responses)
