#!/usr/bin/env python3
"""Drive the final-output Plan tab with a synthetic tracked plan.

The plan engine is tested in Python; the canvas tab is JavaScript. This QA loads
the product's own canvas and style assets, opens the reader with a plan, selects
the **Plan** tab and checks that a step, its registries and the coverage row are
rendered. It is a browser QA tool, not part of the suite.

    python3 scripts/qa_task_plan_pane.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANVAS = ("gui/shared/pf-final-canvas.js", "gui/frontend/pf-final-canvas.js",
          "gui/assets/pf-final-canvas.js", "client/src/lib/pf-final-canvas.js")
STYLE = ("gui/shared/pf-doc-style.js", "gui/frontend/pf-doc-style.js",
         "gui/assets/pf-doc-style.js", "client/src/lib/pf-doc-style.js")


def _first(paths):
    return next((ROOT / row for row in paths if (ROOT / row).is_file()), None)


def main() -> int:
    canvas, style = _first(CANVAS), _first(STYLE)
    if canvas is None:
        print("SKIP: this product does not ship the shared final-output canvas")
        return 0
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # pragma: no cover
        print("SKIP: Playwright is unavailable: %s" % exc)
        return 0
    plan = {
        "product": "qa", "task": {"text": "Explain gradient descent",
                                 "domain": "computer_science", "intent": "explanation",
                                 "mode": "swarm_solo", "sources": ["web"]},
        "steps": [
            {"id": "understand", "label": "Understand the task", "status": "complete",
             "skills": ["prompt_analysis"], "tools": [], "services": []},
            {"id": "stage-01", "label": "Explore", "status": "not_observed",
             "skills": ["exploration"], "tools": ["pdfcraft"], "services": ["llm_provider"]},
        ],
        "coverage": {"skills": {"required": ["prompt_analysis"], "available": ["prompt_analysis"], "missing": []},
                     "tools": {"required": ["pdfcraft"], "available": ["pdfcraft"], "missing": []},
                     "services": {"required": ["llm_provider"], "available": ["llm_provider"], "missing": []},
                     "ratio": 1.0, "complete": True},
        "tracking": {"not_observed": ["pdfcraft"]},
    }
    page_html = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="%s"><link rel="stylesheet" href="%s"></head><body>
<script src="%s"></script><script src="%s"></script><script>
PFFinalCanvas.open({title:'Plan QA', blocks:[{type:'paragraph', text:'Answer'}],
  taskPlan: %s});
</script></body></html>""" % (
        canvas.with_suffix(".css").resolve().as_uri(), style.with_suffix(".css").resolve().as_uri(),
        canvas.resolve().as_uri(), style.resolve().as_uri(), json.dumps(plan))
    tmp = Path(tempfile.mkdtemp(prefix="qa-task-plan."))
    page_path = tmp / "pane.html"
    page_path.write_text(page_html, encoding="utf-8")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1400, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(page_path.as_uri())
            page.wait_for_timeout(400)
            page.get_by_role("tab", name="Plan").click()
            page.wait_for_timeout(300)
            text = page.eval_on_selector(".pf-canvas-workbench", "e => e.textContent")
            assert "Understand the task" in text, text
            assert "prompt_analysis" in text, text
            assert "not_observed" in text or "not observed" in text, text
            assert "Every required skill/tool/service" in text, text
            assert not errors, errors[:3]
            browser.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({"status": "pass", "plan_steps": 2, "tab": "Plan"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
