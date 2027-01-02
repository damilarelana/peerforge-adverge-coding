"""The FOUNDATIONS diagram layout may not silently fork into two kinds of set.

Every traceability item has its six diagram styles in one canonical place:
`FOUNDATIONS/diagrams/features/<ID>.*` or
`FOUNDATIONS/diagrams/components/<ID>.*`, written by
`scripts/continuity/regenerate.py`. A second, older per-item set exists at the
top level of `FOUNDATIONS/diagrams/` for the 16 bundled items; those files are
placeholder stubs, not generator output, and are recorded in
`FOUNDATIONS/diagrams/legacy_toplevel.txt`.

This test pins the relationship by *content kind*:

* every canonical set is complete, non-empty and generated;
* every top-level per-item set is complete, non-empty and a stub;
* the top-level per-item IDs equal the manifest exactly, so no new item can
  acquire a second, silently-diverging set; and
* an unrecognised shape fails rather than being skipped.

The named COMP-SHELL duplicate from the audit triage is asserted explicitly, and
the rationale lives in `FOUNDATIONS/diagrams/README.md`.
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



import hashlib
import json
import re
from pathlib import Path

ROOT = _repo_root()
FOUND = ROOT / "FOUNDATIONS"
DIAGRAMS = FOUND / "diagrams"
MANIFEST = DIAGRAMS / "legacy_toplevel.txt"
README = DIAGRAMS / "README.md"

SIX_STYLES = (
    ".mmd",
    ".txt",
    ".archify.json",
    ".editorial.html",
    ".graphify.json",
    ".lieflat.html",
)

ITEM_FILE_RE = re.compile(
    r"^(?P<id>(?:FEAT|COMP)-[A-Z0-9-]+?)"
    r"(?P<style>\.mmd|\.txt|\.archify\.json|\.editorial\.html|\.graphify\.json|\.lieflat\.html)$"
)


def item_ids() -> list:
    """Read item IDs from the traceability YAML, the canonical source of items."""
    import yaml

    ids = []
    for kind in ("features", "components"):
        for path in sorted((FOUND / kind).glob("*.yaml")):
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            assert isinstance(doc, dict) and doc.get("id"), (
                "%s declares no id" % path.name)
            ids.append(str(doc["id"]))
    assert len(ids) == len(set(ids)), "duplicate item id in FOUNDATIONS"
    return ids


def manifest_ids() -> list:
    assert MANIFEST.is_file(), "missing %s" % MANIFEST
    ids = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            ids.append(line)
    return ids


def classify(style: str, path: Path) -> str:
    """Return 'generated', 'stub' or 'unknown' for one diagram file.

    The two shapes are the ones `scripts/continuity/regenerate.py` writes and
    the placeholder shape that predates it. Nothing here trusts a filename or a
    directory: the bytes decide.
    """
    text = path.read_text(encoding="utf-8")
    if style == ".mmd":
        if ":::focal" in text and "classDef focal" in text:
            return "generated"
        if "flowchart LR" in text and "classDef" not in text:
            return "stub"
        return "unknown"
    if style == ".txt":
        if "\u250c" in text and "\u2502" in text and "\u251c" in text:
            return "generated"
        if text.lstrip().startswith("+") and "|" in text:
            return "stub"
        return "unknown"
    if style == ".archify.json":
        doc = json.loads(text)
        if doc.get("schema_version") == "2.0" and doc.get("diagram_type") == "architecture":
            return "generated"
        if doc.get("type") == "architecture" and "schema_version" not in doc:
            return "stub"
        return "unknown"
    if style == ".graphify.json":
        doc = json.loads(text)
        edges = doc.get("edges") or [{}]
        if "meta" in doc and "label" in edges[0]:
            return "generated"
        if "meta" not in doc and "relation" in edges[0]:
            return "stub"
        return "unknown"
    if style == ".editorial.html":
        if "<ul>" in text and "<li>" in text:
            return "generated"
        if "<ul>" not in text:
            return "stub"
        return "unknown"
    if style == ".lieflat.html":
        if "<table" in text and "<th>Relation" in text:
            return "generated"
        if "<svg" in text:
            return "stub"
        return "unknown"
    raise AssertionError("unhandled diagram style: %s" % style)


def set_files(base: Path, item_id: str) -> list:
    return [base / (item_id + style) for style in SIX_STYLES]


def top_level_item_ids() -> set:
    found = set()
    for path in DIAGRAMS.iterdir():
        if path.is_file():
            match = ITEM_FILE_RE.match(path.name)
            if match:
                found.add(match.group("id"))
    return found


def test_every_item_has_a_complete_generated_canonical_set():
    ids = item_ids()
    assert len(ids) == 16, "expected the 14 features + 2 components, found %d" % len(ids)
    problems = []
    for item_id in ids:
        base = DIAGRAMS / ("components" if item_id.startswith("COMP-") else "features")
        for path in set_files(base, item_id):
            if not path.is_file():
                problems.append("missing canonical file %s" % path.relative_to(ROOT))
                continue
            if path.stat().st_size == 0:
                problems.append("empty canonical file %s" % path.relative_to(ROOT))
                continue
            style = next(s for s in SIX_STYLES if path.name.endswith(s))
            kind = classify(style, path)
            if kind != "generated":
                problems.append("%s is %s, not generated" % (path.relative_to(ROOT), kind))
    assert not problems, "canonical diagram sets are not generator output:\n" + "\n".join(problems)


def test_top_level_item_sets_are_allowlisted_stubs_only():
    ids = item_ids()
    manifest = manifest_ids()
    assert sorted(manifest) == sorted(ids), (
        "legacy_toplevel.txt does not list exactly the FOUNDATIONS items: "
        "manifest=%r items=%r" % (sorted(manifest), sorted(ids)))
    assert top_level_item_ids() == set(manifest), (
        "top-level per-item diagram files are not exactly the manifest: extra=%r missing=%r"
        % (sorted(top_level_item_ids() - set(manifest)),
           sorted(set(manifest) - top_level_item_ids())))
    problems = []
    for item_id in manifest:
        for path in set_files(DIAGRAMS, item_id):
            if not path.is_file():
                problems.append("manifest id %s is missing top-level file %s"
                                % (item_id, path.name))
                continue
            if path.stat().st_size == 0:
                problems.append("empty legacy file %s" % path.relative_to(ROOT))
                continue
            style = next(s for s in SIX_STYLES if path.name.endswith(s))
            kind = classify(style, path)
            if kind != "stub":
                problems.append("%s is %s, not the recorded stub"
                                % (path.relative_to(ROOT), kind))
    assert not problems, (
        "top-level sets must stay the recorded stubs; a generated set here is "
        "the silent kind-divergence this test prevents:\n" + "\n".join(problems))


def test_comp_shell_duplicate_is_generated_canonical_and_stub_legacy():
    """The named COMP-SHELL pair, asserted explicitly, not left to convention."""
    canonical = DIAGRAMS / "components"
    legacy_kinds = [classify(style, DIAGRAMS / ("COMP-SHELL" + style))
                    for style in SIX_STYLES]
    canonical_kinds = [classify(style, canonical / ("COMP-SHELL" + style))
                       for style in SIX_STYLES]
    assert legacy_kinds == ["stub"] * len(SIX_STYLES), legacy_kinds
    assert canonical_kinds == ["generated"] * len(SIX_STYLES), canonical_kinds
    legacy_mmd = hashlib.md5(
        (DIAGRAMS / "COMP-SHELL.mmd").read_bytes()).hexdigest()
    canonical_mmd = hashlib.md5(
        (canonical / "COMP-SHELL.mmd").read_bytes()).hexdigest()
    assert legacy_mmd != canonical_mmd, (
        "the two COMP-SHELL sets became byte-identical; the recorded "
        "source-vs-legacy relationship no longer describes the tree")
    # The canonical set carries the real traceability edges; the stub does not.
    canonical_text = (canonical / "COMP-SHELL.mmd").read_text(encoding="utf-8")
    assert "FEAT-UI-SHELL" in canonical_text and "INV-5020" in canonical_text
    legacy_text = (DIAGRAMS / "COMP-SHELL.mmd").read_text(encoding="utf-8")
    assert "FEAT-UI-SHELL" not in legacy_text and "INV-5020" not in legacy_text


def test_the_reconciliation_rule_is_documented():
    text = README.read_text(encoding="utf-8")
    assert "legacy_toplevel.txt" in text
    assert "components/COMP-SHELL" in text
    assert "tests/test_foundations_diagrams.py" in text
    # The canonical writer is named so a future generator edit has a pointer.
    assert "scripts/continuity/regenerate.py" in text
