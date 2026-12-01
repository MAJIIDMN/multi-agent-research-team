import pytest
from pydantic import BaseModel

from researchkit.core.budget import Budget, BudgetExceeded
from researchkit.core.registry import LLM_CLIENTS
from researchkit.core.trace import MemorySink, Tracer
from researchkit.llm.metered import MeteredLLM
from researchkit.llm.pricing import PriceTable, load_prices
from researchkit.llm.scripted import ScriptedLLM

pytestmark = pytest.mark.anyio


class Answer(BaseModel):
    text: str


def test_repo_price_table_has_current_claude_models():
    table = load_prices("configs/pricing.yaml")
    assert table.cost("claude-sonnet-5-5", 1_000_000, 1_000_000) == pytest.approx(12.0)
    assert table.cost("unknown-model", 10, 10) is None


def test_long_context_tier_applies_above_threshold():
    table = load_prices("configs/pricing.yaml")
    assert table.cost("claude-haiku-5-5", 100_000, 0) == pytest.approx(0.01)
    assert table.cost("claude-haiku-5-5", 200_000, 0) == pytest.approx(0.10)


async def test_scripted_llm_replays_in_order_then_fails():
    llm = LLM_CLIENTS.create({"impl": "scripted", "responses": {"Answer": [{"text": "a"}]}})
    obj, usage = await llm.generate_structured("sys", "user", Answer)
    assert obj.text == "a" and usage.calls == 1
    with pytest.raises(LookupError):
        await llm.generate_structured("sys", "user", Answer)


def _metered(llm, budget, sink, model_price=1.0):
    prices = PriceTable(models={"m": {"input": model_price, "output": model_price}})
    return MeteredLLM(llm, budget, Tracer("r", [sink]), prices)


async def test_metered_llm_records_cost_and_traces_with_otel_names():
    sink = MemorySink()
    budget = Budget()
    llm = ScriptedLLM(model="m")
    llm.add(Answer, {"text": "x"})
    _, usage = (
        await _metered(llm, budget, sink)
        .for_agent("writer")
        .generate_structured("s" * 4000, "", Answer)
    )
    assert usage.cost_usd == pytest.approx((1000 + usage.output_tokens) / 1_000_000)
    assert budget.usage.calls == 1
    event = sink.events[0]
    assert event.agent == "writer"
    assert event.attrs["gen_ai.usage.input_tokens"] == 1000


async def test_metered_llm_refuses_calls_past_the_budget():
    llm = ScriptedLLM(model="m")
    llm.add(Answer, {"text": "1"}, {"text": "2"})
    agent = _metered(llm, Budget(max_llm_calls=1), MemorySink()).for_agent("critic")
    await agent.generate_structured("s", "u", Answer)
    with pytest.raises(BudgetExceeded):
        await agent.generate_structured("s", "u", Answer)
    assert len(llm.calls) == 1


async def test_unpriced_model_is_flagged_not_guessed():
    sink = MemorySink()
    llm = ScriptedLLM(model="other")
    llm.add(Answer, {"text": "x"})
    _, usage = (
        await _metered(llm, Budget(), sink).for_agent("a").generate_structured("s", "u", Answer)
    )
    assert usage.cost_usd == 0.0
    assert sink.events[0].attrs["cost_known"] is False
