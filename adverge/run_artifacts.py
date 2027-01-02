# adverge/run_artifacts.py
"""Run-detail artifacts: the final text plus a self-contained status figure.

The first sibling slice of the cross-repo canvas programme. The figure carries
its own title, labels and footnote so it remains readable when saved alone; the
document manifest is the shared `output_manifest` contract.
"""
from __future__ import annotations

import hashlib
import html
from typing import Any, Dict, List, Mapping

from .output_manifest import Artifact

WIDTH, HEIGHT = 760, 230


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def status_svg(task_id: str, status: Mapping[str, Any] | None) -> str:
    status = status if isinstance(status, Mapping) else {}
    verdict = str(status.get("status") or "unknown")
    mode = str(status.get("mode") or "—")
    duration = status.get("duration_ms")
    tokens = status.get("tokens") or {}
    total_tokens = tokens.get("total") if isinstance(tokens, Mapping) else None
    output_bytes = status.get("result_bytes")
    rows = [
        ("Status", verdict),
        ("Mode", mode),
        ("Duration", ("%.1fs" % (float(duration) / 1000.0)) if duration else "—"),
        ("Tokens", str(total_tokens) if total_tokens is not None else "—"),
        ("Output bytes", str(output_bytes) if output_bytes is not None else "—"),
    ]
    body = []
    for index, (label, value) in enumerate(rows):
        y = 84 + index * 26
        body.append('<text x="20" y="%d" fill="#98a2ad" font-family="system-ui" font-size="10">%s</text>'
                    % (y, _esc(label)))
        body.append('<text x="140" y="%d" fill="#eef1f3" font-family="system-ui" font-size="11">%s</text>'
                    % (y, _esc(value)))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="t d">'
        '<title id="t">Run status — %s</title><desc id="d">Final status figure for run %s</desc>'
        '<rect width="100%%" height="100%%" rx="8" fill="#101419"/>'
        '<rect x="0.5" y="0.5" width="%d" height="%d" rx="8" fill="none" stroke="#2c3540"/>'
        '<text x="20" y="28" fill="#eef1f3" font-family="system-ui" font-size="14" font-weight="600">Run status</text>'
        '<text x="20" y="46" fill="#98a2ad" font-family="system-ui" font-size="10">%s · %s</text>'
        '%s'
        '<text x="20" y="%d" fill="#98a2ad" font-family="system-ui" font-size="9">Run %s · generated from the recorded run state, not a model</text>'
        '</svg>'
        % (WIDTH, HEIGHT, WIDTH, HEIGHT, _esc(task_id), _esc(task_id),
           WIDTH - 1, HEIGHT - 1, _esc(task_id), _esc(verdict),
           "".join(body), HEIGHT - 12, _esc(task_id)))


def build(task_id: str, status: Mapping[str, Any] | None,
          output: str) -> List[Dict[str, Any]]:
    task_id = str(task_id)
    output = str(output or "")
    document = Artifact(
        id="run-output", kind="document", mime="text/markdown",
        title="Final output", caption="The run's final answer.",
        alt="Final output text.", source={"run_id": task_id},
        provenance={"generator": "product"},
        status="built", sha256=hashlib.sha256(output.encode("utf-8")).hexdigest(),
        bytes=len(output.encode("utf-8")), licence="generated")
    svg = status_svg(task_id, status)
    figure = Artifact(
        id="run-status", kind="figure", mime="image/svg+xml",
        title="Run status", caption="Status, mode, duration, tokens and output size.",
        alt="Run status figure.", source={"run_id": task_id},
        provenance={"generator": "product"}, status="built",
        sha256=hashlib.sha256(svg.encode("utf-8")).hexdigest(),
        bytes=len(svg.encode("utf-8")), licence="generated")
    document_row = document.as_dict()
    # The document's own text travels with the row, so the console can show the
    # final answer without a second read. It was omitted here while supervisor's
    # builder carried it, which is why only supervisor had a document row a
    # viewer could render.
    document_row["text"] = output
    figure_row = figure.as_dict()
    # The inline renderer needs the drawing; the manifest still validates.
    figure_row["svg"] = svg
    return [document_row, figure_row]
