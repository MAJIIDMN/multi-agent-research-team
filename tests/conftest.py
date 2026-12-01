from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = str(ROOT / "data" / "fixtures")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def fixtures_path() -> str:
    return FIXTURES


@pytest.fixture
def make_ctx(tmp_path):
    """Builds a RunContext over the fixture corpus with a memory trace sink."""
    from researchkit.config import ResearchConfig, Settings
    from researchkit.core.budget import Budget
    from researchkit.core.context import RunContext
    from researchkit.core.notes import NotesStore
    from researchkit.core.registry import FETCHERS, SEARCH
    from researchkit.core.trace import MemorySink, Tracer
    from researchkit.llm.metered import MeteredLLM
    from researchkit.llm.pricing import PriceTable
    from researchkit.llm.scripted import ScriptedLLM
    from researchkit.tools.toolbox import Toolbox

    def _make(llm=None, **config):
        cfg = ResearchConfig.model_validate(config)
        sink = MemorySink()
        tracer = Tracer("test", [sink])
        notes = NotesStore()
        budget = Budget(cfg.budget.max_llm_calls, cfg.budget.max_cost_usd)
        tools = Toolbox(
            SEARCH.create({"impl": "fixture", "path": FIXTURES}),
            FETCHERS.create({"impl": "fixture", "path": FIXTURES}),
            notes,
            tracer,
        )
        ctx = RunContext(
            run_id="test",
            run_dir=tmp_path,
            config=cfg,
            settings=Settings(_env_file=None),
            notes=notes,
            budget=budget,
            tracer=tracer,
            llm=MeteredLLM(llm or ScriptedLLM(), budget, tracer, PriceTable()),
            tools=tools,
        )
        ctx.sink = sink
        return ctx

    return _make
