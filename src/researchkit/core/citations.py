"""Deterministic citation checks. Runs on every report, whatever wrote it.

Reports cite with `[n]` markers that index `Report.citations` (1-based). A citation is valid only if
its URL was actually fetched or quoted during the run, which catches invented URLs.
"""

from __future__ import annotations

import re

from researchkit.core.notes import NotesStore
from researchkit.core.schemas import Report

_MARKER = re.compile(r"\[(\d+)\]")


def cited_indices(markdown: str) -> list[int]:
    return [int(m) for m in _MARKER.findall(markdown)]


def validate_report(report: Report, notes: NotesStore) -> Report:
    invalid = [url for url in report.citations if not notes.knows_url(url)]
    dangling = sorted(
        {i for i in cited_indices(report.markdown) if not 1 <= i <= len(report.citations)}
    )
    invalid += [f"[{i}] (no such citation)" for i in dangling]
    return report.model_copy(update={"invalid_citations": invalid})
