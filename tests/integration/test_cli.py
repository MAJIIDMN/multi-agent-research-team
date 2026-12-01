import json

from typer.testing import CliRunner

from researchkit.cli import app

runner = CliRunner()


def test_run_writes_report_result_and_trace(tmp_path):
    result = runner.invoke(
        app,
        [
            "run",
            "How much electricity does the tidal plant supply?",
            "-s",
            f"runs_dir={tmp_path}",
            "--no-show",
        ],
    )
    assert result.exit_code == 0, result.output
    (run_dir,) = tmp_path.iterdir()
    assert "70 percent" in (run_dir / "report.md").read_text()
    assert json.loads((run_dir / "result.json").read_text())["system"] == "multi"
    assert (run_dir / "trace.jsonl").stat().st_size > 0


def test_bad_override_fails_with_message(tmp_path):
    result = runner.invoke(
        app, ["run", "q", "-s", "planner.impl=nope", "-s", f"runs_dir={tmp_path}"]
    )
    assert result.exit_code != 0
    assert "nope" in str(result.exception)


def test_stages_lists_builtin_names():
    result = runner.invoke(app, ["stages"])
    assert "extractive" in result.output and "passthrough" in result.output


def test_eval_writes_rows_and_summary(tmp_path):
    out = tmp_path / "ev"
    result = runner.invoke(
        app, ["eval", "--limit", "2", "--out", str(out), "-s", f"runs_dir={tmp_path}"]
    )
    assert result.exit_code == 0, result.output
    rows = (out / "results.jsonl").read_text().splitlines()
    summary = json.loads((out / "summary.json").read_text())
    assert len(rows) == 2 and summary["questions"] == 2
    assert summary["citation_validity"] == 1.0


def test_ablation_compares_three_systems(tmp_path):
    out = tmp_path / "ab"
    result = runner.invoke(
        app, ["ablation", "--limit", "2", "--out", str(out), "-s", f"runs_dir={tmp_path}"]
    )
    assert result.exit_code == 0, result.output
    table = (out / "ablation.md").read_text()
    for system in ("single", "multi_no_critic", "multi"):
        assert f"| {system} |" in table
