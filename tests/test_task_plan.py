"""Task plan: understanding -> steps -> skills/tools/services -> tracking."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from adverge import task_plan

ROOT = Path(__file__).resolve().parents[1]


def _route(intent: str = "explanation"):
    return {
        "product": "research",
        "domain": "computer_science",
        "intent": intent,
        "sources": ["web", "academic"],
        "stages": [
            {"id": "explore", "label": "Explore", "mode": "work_apart"},
            {"id": "prove", "label": "Prove", "mode": "work_together"},
            {"id": "judge", "label": "Judge", "mode": "outside_check"},
        ],
    }


def _understanding():
    return {"domain": "computer_science", "intent": "explanation",
            "sources": ["web", "academic"],
            "brief": {"search_query": "gradient descent"}}


def test_the_plan_names_ordered_steps_and_their_registries():
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    assert plan["product"] == task_plan.load_catalog()["product"]
    assert [step["id"] for step in plan["steps"]] == [
        "understand", "route", "stage-01", "stage-02", "stage-03", "verify", "deliver"]
    assert plan["steps"][2]["skills"] == ["exploration"]
    assert plan["steps"][3]["skills"] == ["synthesis", "critique"]
    assert plan["steps"][-2]["skills"] == ["verification"]
    assert plan["required"]["skills"]
    assert plan["required"]["tools"]
    assert plan["coverage"]["complete"] is True
    assert plan["steps"][0]["status"] == "complete"
    assert plan["steps"][2]["status"] == "pending"


def test_finish_marks_only_the_stages_the_run_recorded():
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    task_plan.finish(plan, {"status": "completed", "stages_completed": 2,
                            "final_output": "/tmp/final.md"}, None)
    assert [step["status"] for step in plan["steps"]][2:5] == [
        "complete", "complete", "not_observed"]
    assert plan["steps"][-1]["status"] == "complete"
    assert plan["steps"][-2]["status"] == "not_observed"
    assert "prompt_analysis" in plan["tracking"]["used"]["skills"]
    assert "pdfcraft" in plan["tracking"]["not_observed"]


def test_a_recorded_stage_ledger_refines_the_stage_status():
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    task_plan.finish(plan, {"status": "completed",
                            "stages": [{"id": "Explore", "status": "success"},
                                       {"id": "Prove", "status": "failed"}]}, None)
    statuses = {step["id"]: step["status"] for step in plan["steps"]}
    assert statuses["stage-01"] == "complete"
    assert statuses["stage-02"] == "failed"
    assert statuses["stage-03"] == "not_observed"


def test_a_broken_run_marks_the_open_step_failed():
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    task_plan.finish(plan, {"status": "error", "error": "provider down"}, None)
    assert any(step["status"] == "failed" for step in plan["steps"])
    assert plan["status"] == "error"


def test_a_missing_tool_is_named_in_coverage_and_never_hidden(tmp_path):
    catalog = task_plan.load_catalog()
    catalog["tools"].append({"id": "pdfcraft", "label": "PdfCraft",
                             "probe": "command:definitely-not-installed"})
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", catalog=catalog, root=ROOT)
    assert "pdfcraft" in plan["coverage"]["tools"]["missing"]
    assert plan["coverage"]["complete"] is False


def test_write_and_load_round_trip(tmp_path):
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    path = task_plan.write(plan, tmp_path)
    assert path.is_file()
    loaded = task_plan.load(tmp_path)
    assert loaded["schema_version"] == plan["schema_version"]
    assert json.loads(path.read_text(encoding="utf-8"))["task"]["intent"] == "explanation"


@pytest.mark.skipif(not (shutil.which("pdfcraft-cli") and shutil.which("wordcraft-cli")),
                    reason="PdfCraft and WordCraft are not both installed")
def test_the_final_markdown_is_converted_into_a_checked_pdf(tmp_path):
    task_dir = tmp_path / "task"
    final = task_dir / "final" / "stage_output.md"
    final.parent.mkdir(parents=True)
    final.write_text("# Deterministic PDF\n\nA short report with a table.\n", encoding="utf-8")
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    task_plan.finish(plan, {"status": "completed", "stages_completed": 3,
                            "final_output": str(final)}, task_dir)
    assert "wordcraft" in plan["tracking"]["used"]["tools"]
    assert "pdfcraft" in plan["tracking"]["used"]["tools"]
    assert list(final.parent.glob("*-wordcraft.pdf"))
    assert plan["steps"][-2]["status"] == "complete"


@pytest.mark.skipif(not shutil.which("pdfcraft-cli"), reason="PdfCraft is not installed")
def test_a_pdf_artifact_is_verified_with_pdfcraft(tmp_path):
    source = ROOT / "docs" / "user-guide" / "user-guide.pdf"
    (tmp_path / "final").mkdir()
    (tmp_path / "final" / "report.pdf").write_bytes(source.read_bytes())
    plan = task_plan.build("Explain gradient descent", _route(), _understanding(),
                           "swarm_convergence", root=ROOT)
    task_plan.finish(plan, {"status": "completed", "stages_completed": 3,
                            "final_output": str(tmp_path / "final" / "report.pdf")},
                     tmp_path)
    assert "pdfcraft" in plan["tracking"]["used"]["tools"]
    assert plan["steps"][-2]["status"] == "complete"
