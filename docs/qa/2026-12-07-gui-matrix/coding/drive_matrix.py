#!/usr/bin/env python3
"""Drive the coding console's GUI matrix, including its dialogs.

This is the durable driver behind `index.md`; the manifest and screenshots stay
the artefact a reader checks. It is deliberately self-contained: it starts from
a server URL, uses the page's same-origin session (no hand-copied key), and adds
the throwaway records it is about to delete through the same API the UI uses.

    # server: production/code, ADVERGE_STATE_DIR=/tmp/coding-qa-state \
    #         ADVERGE_AGENT_MODE=http python3 -m uvicorn gui.backend.main:app
    python3 docs/qa/2026-12-07-gui-matrix/coding/drive_matrix.py --all --live-run

Without ``--live-run`` it captures surfaces and dialogs only; without ``--all``
it captures the dialog shots and leaves the nine page shots alone.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
VIEWPORT = {"width": 1440, "height": 1000}


def _api(page, method: str, path: str, body: Any = None) -> Dict[str, Any]:
    """One same-origin call with the console's session cookie."""
    return page.evaluate(
        """async ([method, path, body]) => {
            const options = {method, credentials: 'same-origin',
                             headers: {'Content-Type': 'application/json'}};
            if (body !== null) options.body = JSON.stringify(body);
            const response = await fetch(path, options);
            const payload = await response.json().catch(() => ({}));
            return {status: response.status, payload};
        }""",
        [method, path, body],
    )


def _shot(page, name: str) -> None:
    page.screenshot(path=str(HERE / name), full_page=False)
    print("shot", name)


def _settle(page, ms: int = 900) -> None:
    page.wait_for_timeout(ms)


def _static_pages(page, base: str) -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    for row in manifest:
        page.goto(base + row["route"], wait_until="networkidle")
        _settle(page, 700)
        _shot(page, row["file"])


def _help_drawer(page, base: str) -> None:
    page.goto(base + "/#/work/swarm_solo", wait_until="networkidle")
    _settle(page)
    page.click('[data-testid="help-open"]')
    _settle(page, 400)
    _shot(page, "10-help-drawer.png")
    page.click('[data-testid="help-close"]')
    _settle(page, 300)


def _provider_dialog(page, base: str, evidence: List[Dict[str, Any]],
                     dialogs: List[str]) -> None:
    _api(page, "DELETE", "/api/v3/settings/providers/qa-temp?force=1")
    _api(page, "POST", "/api/v3/settings/providers", {
        "id": "qa-temp", "provider": "custom", "display_name": "QA Temp",
        "base_url": "https://example.invalid/v1", "api_protocol": "openai-chat",
        "api_key_env": "QA_TEMP_KEY", "key_required": False,
        "model": "temp", "models": [{"id": "temp"}],
    })
    page.goto(base + "/#/settings/providers", wait_until="networkidle")
    _settle(page)
    dialogs.clear()
    # QA Temp is the second record; its Delete is the second Delete button.
    deletes = [b for b in page.query_selector_all("button")
               if (b.inner_text() or "").strip() == "Delete"]
    if len(deletes) < 2:
        raise RuntimeError("QA Temp's Delete control was not rendered")
    deletes[-1].click()
    _settle(page, 1200)
    evidence.append({"dialog": "provider-delete", "messages": list(dialogs)})
    _shot(page, "11-provider-delete.png")


def _source_dialog(page, base: str, evidence: List[Dict[str, Any]],
                   dialogs: List[str]) -> None:
    _api(page, "POST", "/api/v3/sources/text", {
        "title": "qa-dialog-source.md",
        "body": "This note exists only to drive the delete confirmation.",
    })
    page.goto(base + "/#/sources/library", wait_until="networkidle")
    _settle(page)
    rows = page.query_selector_all('[data-testid="source-row"]')
    if not rows:
        raise RuntimeError("no source row rendered")
    rows[0].click()
    _settle(page, 500)
    dialogs.clear()
    deletes = [b for b in page.query_selector_all("button")
               if (b.inner_text() or "").strip() == "Delete"]
    if not deletes:
        raise RuntimeError("the selected source has no Delete control")
    deletes[-1].click()
    _settle(page, 1200)
    evidence.append({"dialog": "source-delete", "messages": list(dialogs)})
    _shot(page, "12-source-delete.png")


def _settings_dialog(page, base: str, evidence: List[Dict[str, Any]],
                     dialogs: List[str]) -> None:
    page.goto(base + "/#/settings/data", wait_until="networkidle")
    _settle(page)
    dialogs.clear()
    page.get_by_text("Clear local data", exact=True).click()
    _settle(page, 1000)
    evidence.append({"dialog": "settings-clear", "messages": list(dialogs)})
    _shot(page, "13-settings-clear.png")


def _live_run(page, base: str, evidence: List[Dict[str, Any]]) -> None:
    page.goto(base + "/#/work/swarm_solo", wait_until="networkidle")
    _settle(page, 1200)
    page.query_selector("textarea").fill(
        "Create a file hello.py whose only content is: print('hello')")
    page.click('[data-testid="submit-task"]')
    _settle(page, 1500)
    text = page.inner_text("body")
    match = re.search(r"run ([0-9a-f-]{36})", text)
    if not match:
        raise RuntimeError("the run id did not appear after submit")
    task_id = match.group(1)
    deadline = time.time() + 150
    status: Dict[str, Any] = {}
    while time.time() < deadline:
        status = _api(page, "GET", "/api/v3/status/" + task_id)["payload"]
        if str(status.get("status")) in {
                "completed", "failed", "cancelled", "blocked", "error",
                "timeout", "winner_selected", "interrupted"}:
            break
        time.sleep(3)
    if not status:
        raise RuntimeError("the run produced no status")
    _settle(page, 1800)
    _shot(page, "14-run-live.png")
    artefacts = _api(page, "GET", "/api/v3/run/" + task_id + "/artefacts")["payload"]
    page.goto(base + "/#/runs/all", wait_until="networkidle")
    _settle(page, 800)
    _shot(page, "15-runs-live.png")
    evidence.append({
        "dialog": "live-run",
        "task_id": task_id,
        "status": status.get("status"),
        "tokens": status.get("tokens"),
        "cost_usd": status.get("cost_usd"),
        "verification": status.get("verification"),
        "engine": artefacts.get("engine"),
        "deliverable": artefacts.get("deliverable"),
    })
    print(json.dumps(evidence[-1], indent=2))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--all", action="store_true",
                        help="also re-capture the nine page shots")
    parser.add_argument("--live-run", action="store_true",
                        help="start one AC run from the UI and wait for it")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    evidence: List[Dict[str, Any]] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport=VIEWPORT)
        page.goto(base + "/", wait_until="networkidle")
        _settle(page)
        dialogs: List[str] = []
        page.on("dialog", lambda dialog: (dialogs.append(dialog.message),
                                          dialog.accept()))
        if args.all:
            _static_pages(page, base)
        _help_drawer(page, base)
        _provider_dialog(page, base, evidence, dialogs)
        _source_dialog(page, base, evidence, dialogs)
        _settings_dialog(page, base, evidence, dialogs)
        if args.live_run:
            _live_run(page, base, evidence)
        browser.close()
    (HERE / "dialog-evidence.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("wrote dialog-evidence.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
