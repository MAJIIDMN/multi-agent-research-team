"""Trace sinks and the per-run tracer that stamps events with the run id and time."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from researchkit.core.registry import TRACE_SINKS, NoParams
from researchkit.core.schemas import TraceEvent


class MemorySink:
    def __init__(self) -> None:
        self.events: list[TraceEvent] = []

    def emit(self, event: TraceEvent) -> None:
        self.events.append(event)

    def close(self) -> None:
        pass


class JsonlSink:
    """One JSON object per line, flushed per event so a viewer can tail the file live."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._fh = path.open("a", encoding="utf-8")

    def emit(self, event: TraceEvent) -> None:
        self._fh.write(event.model_dump_json() + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


@TRACE_SINKS.register("memory")
def _memory(params: NoParams, **_: Any) -> MemorySink:
    return MemorySink()


@TRACE_SINKS.register("jsonl")
def _jsonl(params: NoParams, run_dir: Path, **_: Any) -> JsonlSink:
    return JsonlSink(Path(run_dir) / "trace.jsonl")


class Tracer:
    def __init__(self, run_id: str, sinks: list[Any]) -> None:
        self.run_id = run_id
        self.sinks = sinks

    def emit(self, agent: str, event: str, **attrs: Any) -> None:
        record = TraceEvent(
            ts=time.time(), run_id=self.run_id, agent=agent, event=event, attrs=attrs
        )
        for sink in self.sinks:
            sink.emit(record)

    def close(self) -> None:
        for sink in self.sinks:
            sink.close()
