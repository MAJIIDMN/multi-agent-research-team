"""Adapters tested against stub SDK clients: request shape, parsing, usage, and failure modes."""

from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel

from researchkit.llm.anthropic_client import AnthropicLLM, AnthropicParams, LLMRefusal
from researchkit.llm.openai_compat import OpenAICompatLLM, OpenAICompatParams
from researchkit.llm.schema import parse_json, strict_schema

pytestmark = pytest.mark.anyio


class Item(BaseModel):
    name: str
    score: float = 0.5


class Plan(BaseModel):
    items: list[Item]


def test_strict_schema_inlines_refs_and_requires_every_field():
    schema = strict_schema(Plan)
    item = schema["properties"]["items"]["items"]
    assert "$defs" not in schema and "$ref" not in str(schema)
    assert item["required"] == ["name", "score"] and item["additionalProperties"] is False
    assert "default" not in str(schema)


def test_parse_json_strips_code_fence():
    assert parse_json('```json\n{"name": "a", "score": 1}\n```', Item).name == "a"


class _Recorder:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    async def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def _anthropic_response(text='{"name": "x", "score": 0.9}', stop="end_turn"):
    return NS(
        stop_reason=stop,
        stop_details=NS(category="cyber"),
        content=[NS(type="thinking", thinking=""), NS(type="text", text=text)],
        usage=NS(input_tokens=120, output_tokens=30),
    )


def _anthropic(model, response):
    rec = _Recorder(response)
    client = NS(messages=rec, beta=NS(messages=rec))
    return AnthropicLLM(AnthropicParams(model=model), client=client), rec


async def test_anthropic_sends_schema_and_effort_and_reads_usage():
    llm, rec = _anthropic("claude-haiku-5-5", _anthropic_response())
    obj, usage = await llm.generate_structured("sys", "user", Item)
    assert obj == Item(name="x", score=0.9)
    assert (usage.input_tokens, usage.output_tokens) == (120, 30)
    assert rec.kwargs["output_config"]["effort"] == "medium"
    assert rec.kwargs["output_config"]["format"]["type"] == "json_schema"
    assert "fallbacks" not in rec.kwargs


async def test_anthropic_enables_refusal_fallback_on_supported_models():
    llm, rec = _anthropic("claude-opus-5-5", _anthropic_response())
    await llm.generate_structured("s", "u", Item)
    assert rec.kwargs["fallbacks"] == "default"
    assert rec.kwargs["betas"] == ["server-side-fallback-2026-07-01"]


@pytest.mark.parametrize("stop, error", [("refusal", LLMRefusal), ("max_tokens", RuntimeError)])
async def test_anthropic_raises_on_refusal_and_truncation(stop, error):
    llm, _ = _anthropic("claude-haiku-5-5", _anthropic_response(stop=stop))
    with pytest.raises(error):
        await llm.generate_structured("s", "u", Item)


def _openai(response_format="json_schema", content='{"name": "y", "score": 0.1}', finish="stop"):
    response = NS(
        choices=[NS(finish_reason=finish, message=NS(content=content, refusal=None))],
        usage=NS(prompt_tokens=50, completion_tokens=7),
    )
    rec = _Recorder(response)
    client = NS(chat=NS(completions=rec))
    params = OpenAICompatParams(model="local", response_format=response_format)
    return OpenAICompatLLM(params, client=client), rec


async def test_openai_compat_uses_strict_json_schema():
    llm, rec = _openai()
    obj, usage = await llm.generate_structured("sys", "user", Item)
    assert obj.name == "y" and usage.input_tokens == 50
    assert rec.kwargs["response_format"]["json_schema"]["strict"] is True


async def test_openai_compat_json_object_mode_puts_schema_in_prompt():
    llm, rec = _openai("json_object")
    await llm.generate_structured("sys", "user", Item)
    assert rec.kwargs["response_format"] == {"type": "json_object"}
    assert '"name"' in rec.kwargs["messages"][0]["content"]


async def test_openai_compat_raises_on_truncation():
    llm, _ = _openai(finish="length")
    with pytest.raises(RuntimeError, match="max_tokens"):
        await llm.generate_structured("s", "u", Item)
