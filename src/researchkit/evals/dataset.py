"""Eval questions: JSONL with `id`, `question` and optional `key_facts` (substrings a complete
answer should contain)."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class EvalQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    key_facts: list[str] = Field(default_factory=list)


def load_questions(path: str | Path, limit: int | None = None) -> list[EvalQuestion]:
    items = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                items.append(EvalQuestion.model_validate(json.loads(line)))
            except ValueError as e:
                raise ValueError(f"{path}:{n}: {e}") from e
    ids = [q.id for q in items]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate question ids")
    return items[:limit] if limit else items


def load_rubric(path: str | Path) -> dict[str, str]:
    rubric = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(rubric, dict) or not rubric:
        raise ValueError(f"{path} must map criterion names to descriptions")
    return {str(k): str(v) for k, v in rubric.items()}
