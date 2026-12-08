"""The experiment's inputs stay valid against the pinned researchkit release.

Offline only: the systems in configs/systems run on the fixture corpus with heuristic agents, and
the live configs are only loaded, never run.
"""

import json
from pathlib import Path

import pytest
from researchkit.cli import app
from researchkit.config import load_config
from researchkit.evals.dataset import load_questions, load_rubric
from typer.testing import CliRunner

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = sorted(ROOT.glob("configs/*/*.yaml"))
OFFLINE = sorted(ROOT.glob("configs/systems/*.yaml"))


@pytest.fixture(autouse=True)
def _in_project(monkeypatch):
    monkeypatch.chdir(ROOT)


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_config_loads(path):
    config = load_config(path)
    assert config.orchestrator.impl == "pipeline"


def test_live_configs_cap_spend():
    for path in ROOT.glob("configs/live/*.yaml"):
        assert load_config(path).budget.max_cost_usd <= 1.0, path.name


def test_question_set_and_rubric_load():
    assert load_questions(ROOT / "evals" / "toy_questions.jsonl")
    assert load_rubric(ROOT / "evals" / "rubric.yaml")


@pytest.mark.parametrize("path", OFFLINE, ids=lambda p: p.name)
def test_offline_system_answers_with_valid_citations(path, tmp_path):
    question = "How did kelp farming change the economy, and how did the tern colony recover?"
    result = CliRunner().invoke(
        app, ["run", question, "-c", str(path), "-s", f"runs_dir={tmp_path}", "--no-show"]
    )
    assert result.exit_code == 0, result.output
    (run,) = tmp_path.iterdir()
    report = json.loads((run / "result.json").read_text())["report"]
    assert report["citations"] and not report["invalid_citations"]
