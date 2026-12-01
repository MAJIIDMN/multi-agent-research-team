"""Pydantic model -> strict JSON Schema accepted by both providers' structured-output modes.

Both want every property listed in `required` and `additionalProperties: false`; `$ref`s are inlined
because support for `$defs` varies across OpenAI-compatible servers.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel

_DROP = {"title", "default", "description"}


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].rsplit("/", 1)[-1]])
            out = {k: walk(v) for k, v in node.items() if k not in _DROP}
            if out.get("type") == "object" and "properties" in out:
                out["required"] = list(out["properties"])
                out["additionalProperties"] = False
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(raw)


def parse_json(text: str, schema: type[BaseModel]) -> BaseModel:
    """Validates model output; tolerates a ```json fence some OpenAI-compatible servers add."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return schema.model_validate(json.loads(text))
