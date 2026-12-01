"""Report judges. `heuristic` is a structural smoke check for CI; `llm` (added with the llm
adapters) is the one to report."""

from __future__ import annotations

import re
from typing import Any

from researchkit.core.registry import JUDGES, NoParams
from researchkit.core.schemas import Judgement, Report
from researchkit.core.text import content_tokens


class HeuristicJudge:
    """Scores observable proxies only: question-word coverage, citation density, report shape.
    It cannot tell whether a statement is true."""

    async def judge(self, question: str, report: Report, rubric: dict[str, str]) -> Judgement:
        body = report.markdown
        q = set(content_tokens(question))
        coverage = len(q & set(content_tokens(body))) / len(q) if q else 0.0
        bullets = [ln for ln in body.splitlines() if ln.lstrip().startswith("- ")]
        cited = sum(bool(re.search(r"\[\d+\]", b)) for b in bullets)
        density = cited / len(bullets) if bullets else 0.0
        valid = 1.0 - (
            len(report.invalid_citations) / len(report.citations) if report.citations else 1.0
        )
        gaps = body.count("No sourced findings")
        sections = max(1, body.count("\n## ") - 1)
        structure = (0.5 if "## Sources" in body else 0.0) + 0.5 * (1 - min(1.0, gaps / sections))
        proxies = {
            "accuracy": max(0.0, valid) * density,
            "completeness": coverage,
            "citation_quality": density * max(0.0, valid),
            "structure": structure,
        }
        scores = {name: round(proxies.get(name, 0.0), 4) for name in rubric}
        overall = round(sum(scores.values()) / len(scores), 4) if scores else 0.0
        return Judgement(
            scores=scores, overall=overall, rationale="heuristic proxies, not a quality judgement"
        )


@JUDGES.register("heuristic")
def _heuristic(params: NoParams, **_: Any) -> HeuristicJudge:
    return HeuristicJudge()
