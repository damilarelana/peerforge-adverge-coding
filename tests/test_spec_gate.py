"""COD-15: the spec gate is parameterised, and the debt it reports is named.

Two gates live in research (`design/specs/audits/`). This repository supplies its
own `spec_gate.json` — the terminal Part it expects, the baselines it freezes, and
the checks that are about research's own ledgers rather than about this spec. One
implementation, two declarations.

The tests below pin the four properties the parameterisation is for:

* a config that cannot be read is `gate_unconfigured`, never a silent default;
* an expectation that is *behind* the document is `stale_expectation`, because a
  gate whose declared terminal Part is stale stops meaning anything;
* `not_applicable` is `INFO`, and `INFO` is not `PASS` — `audit.evidence_complete`
  and `ledger.integrity` used to *pass* against research's side files while
  scanning this spec, which is a vacuous pass;
* every FAIL and WARN in a live run appears in `docs/SPEC_GATE_DEBT.md`, and the
  document names nothing the run no longer produces.
"""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
GATE_CFG = CHECKOUT / "design" / "specs" / "audits" / "spec_gate.json"
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
DEBT = ROOT / "docs" / "SPEC_GATE_DEBT.md"


def _audits():
    for ancestor in ROOT.parents:
        candidate = ancestor / "peerforge-adverge-research" / "design" / "specs" / "audits"
        if (candidate / "conformance_v99.py").is_file():
            return candidate
    return None


def _run(tool: str, *extra: str):
    audits = _audits()
    if audits is None:
        return None
    proc = subprocess.run(
        [sys.executable, str(audits / tool), *extra, str(SPEC)],
        capture_output=True, text=True, timeout=900)
    return proc


def _json_run(tool: str, *extra: str):
    proc = _run(tool, "--json", *extra)
    assert proc is not None, "the research gates are absent"
    return json.loads(proc.stdout), proc


def _identities(payload):
    rows = {}
    for row in payload["results"]:
        rows[row.get("ident") or row.get("check")] = row["status"]
    return rows


def test_the_configuration_is_readable_and_declares_this_repo():
    document = json.loads(GATE_CFG.read_text(encoding="utf-8"))
    assert document["repo"] == "peerforge-adverge-coding"
    assert document["spec"] == "design/specs/peerforge-adverge-v9.10-spec.md"
    assert document["version_label"] == "v9.10"
    # the expectation moves with the document it declares; the assertion is
    # that it names the terminal Part, not that the terminal Part never moves
    assert document["expected_max_part"] >= 402
    declared = {next(iter(entry)) if isinstance(entry, dict) else entry
                for entry in document["not_applicable"]}
    assert declared >= {"plans.dispositions", "audit.evidence_complete",
                        "ledger.integrity"}
    # every exemption is argued in writing
    for entry in document["not_applicable"]:
        assert isinstance(entry, dict) and next(iter(entry.values())).strip()


def test_an_unreadable_config_is_gate_unconfigured_not_a_default(tmp_path):
    missing = tmp_path / "spec_gate.json"
    for tool in ("conformance_v99.py", "spec_lint_v992.py"):
        proc = _run(tool, "--config", str(missing))
        assert proc is not None
        assert proc.returncode != 0
        assert "gate_unconfigured" in (proc.stdout + proc.stderr)


def test_an_unknown_key_in_the_config_is_refused(tmp_path):
    bad = tmp_path / "spec_gate.json"
    bad.write_text(json.dumps({"repo": "x", "nonsense": 1}), encoding="utf-8")
    proc = _run("spec_lint_v992.py", "--config", str(bad))
    assert proc is not None
    assert "gate_unconfigured" in (proc.stdout + proc.stderr)
    assert "nonsense" in (proc.stdout + proc.stderr)


def test_an_expectation_behind_the_document_is_stale(tmp_path):
    stale = tmp_path / "spec_gate.json"
    document = json.loads(GATE_CFG.read_text(encoding="utf-8"))
    document["expected_max_part"] = 100
    stale.write_text(json.dumps(document), encoding="utf-8")
    payload, _ = _json_run("conformance_v99.py", "--config", str(stale))
    rows = _identities(payload)
    assert rows.get("registry.expectation") == "FAIL"
    detail = next(row["detail"] for row in payload["results"]
                  if (row.get("ident") or row.get("check")) == "registry.expectation")
    assert "stale_expectation" in detail


def test_not_applicable_is_info_and_never_pass():
    payload, _ = _json_run("conformance_v99.py", "--config", str(GATE_CFG))
    rows = _identities(payload)
    for ident in ("plans.dispositions", "audit.evidence_complete",
                  "ledger.integrity", "corrigenda.anchors"):
        assert rows[ident] == "INFO", (ident, rows[ident])
    assert payload["summary"]["INFO"] == 13
    assert payload["summary"]["FAIL"] == 3
    assert payload["summary"]["PASS"] == 15

    lint, _ = _json_run("spec_lint_v992.py", "--config", str(GATE_CFG))
    lint_rows = _identities(lint)
    assert lint_rows["plans.dispositions"] == "INFO"
    assert lint_rows["corrigenda.anchors"] == "INFO"
    assert lint["summary"]["FAIL"] == 4
    assert lint["summary"]["INFO"] == 4  # only the rows this gate produces


def test_no_finding_is_unnamed_and_no_name_is_stale():
    """The debt document and a live run must describe the same set."""
    text = DEBT.read_text(encoding="utf-8")
    named = set(re.findall(r"^\| `([^`]+)` \|", text, re.M))
    live = set()
    for tool in ("conformance_v99.py", "spec_lint_v992.py"):
        payload, _ = _json_run(tool, "--config", str(GATE_CFG))
        live |= {row.get("ident") or row.get("check")
                 for row in payload["results"]
                 if row["status"] in ("FAIL", "WARN", "INFO")}
    assert live - named == set(), "unnamed finding(s): %s" % sorted(live - named)
    assert named - live == set(), "stale row(s) in the debt doc: %s" % sorted(named - live)


def test_the_recorded_baselines_match_a_live_run():
    for name, tool in (("baseline_v9.10-conformance.json", "conformance_v99.py"),
                       ("baseline_v9.10-lint.json", "spec_lint_v992.py")):
        recorded = json.loads((CHECKOUT / "design" / "specs" / "audits" / name)
                              .read_text(encoding="utf-8"))
        payload, _ = _json_run(tool, "--config", str(GATE_CFG))
        assert payload["summary"] == recorded["summary"], name
        assert payload["sha256"] == recorded["sha256"], name
