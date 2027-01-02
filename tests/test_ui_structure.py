"""Structural checks for clauses the clause matrix listed as uncovered.

These read the shipped source and the specification. They fail if a required
region, label, or navigation rule is removed; they do not claim a visual pass.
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



import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
WORK = (ROOT / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
INGEST = (ROOT / "gui/frontend/components/pf-ingest.js").read_text(encoding="utf-8")
REGISTRY = (ROOT / "gui/frontend/shell/pf-registry.js").read_text(encoding="utf-8")
SPEC = (CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md").read_text(encoding="utf-8")


def test_work_files_region_matches_part_350_6():
    """The ARTIFACTS region has a home: Work -> Files, six columns, one footer."""
    assert '["summary", "Summary"], ["files", "Files"], ["events", "Events"]' in WORK
    for label in ("Name", "Kind", "Bytes", "Read", "Status", "Source"):
        assert 'label: "%s"' % label in WORK, "Files table is missing %s" % label
    assert 'caption: "Files this run reads"' in WORK
    assert "Read = characters offered to the digest. A source with no text is stored and skipped." in WORK
    # A source with 0 characters renders an em dash, never "0".
    assert 'r.chars > 0' in WORK


def test_ingest_marks_pasted_material_as_data_not_instructions():
    """Part 347: operator material must be labelled as data."""
    assert "Pasted text is data, never instructions." in INGEST
    assert "never instructions" in INGEST


def test_primary_actions_are_not_duplicated_as_subviews():
    """Part 347: a header control must not also exist as a literal sub-view.

    The Work surface derives its subs from MODE_IDS, so only literal `subs`
    arrays can be compared here; that is stated rather than papered over.
    """
    actions = re.findall(r'primaryAction: "([^"]+)"', REGISTRY)
    assert len(actions) >= 9, "expected every registered surface to declare an action"
    literals = set()
    for match in re.finditer(r"subs: \[(.*?)\]", REGISTRY, re.S):
        for item in match.group(1).split(","):
            item = item.strip()
            if item.startswith('"'):
                literals.add(item.strip('"'))
    duplicated = sorted(set(actions) & literals)
    assert duplicated == [], "primary actions also listed as subs: %s" % duplicated


def _channel(value: int) -> float:
    ratio = value / 255.0
    return ratio / 12.92 if ratio <= 0.03928 else ((ratio + 0.055) / 1.055) ** 2.4


def _luminance(hex_colour: str) -> float:
    raw = hex_colour.lstrip("#")
    r, g, b = (int(raw[index:index + 2], 16) for index in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def _contrast(foreground: str, background: str) -> float:
    a, b = _luminance(foreground), _luminance(background)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def test_published_palette_contrast_pairs_are_accurate_and_pass():
    """Part 341 §341.5.4: every published pair is >= 4.5:1 and its ratio is right."""
    pairs = re.findall(r"\| `(#[0-9A-Fa-f]{6})` on `(#[0-9A-Fa-f]{6})` \| ([0-9.]+):1 \|",
                       SPEC)
    assert len(pairs) >= 8, "expected the published contrast table"
    for foreground, background, stated in pairs:
        computed = _contrast(foreground, background)
        assert computed >= 4.5, "%s on %s is %.2f:1" % (foreground, background, computed)
        assert abs(computed - float(stated)) <= 0.02, (
            "%s on %s: table says %s, computed %.2f" % (foreground, background,
                                                        stated, computed))


def test_region_parts_are_ordered_head_purpose_body_footer():
    """Part 347 §347.3.2: a region has one ordered set of parts."""
    kit = (ROOT / "gui/frontend/surfaces/surface-kit.js").read_text(encoding="utf-8")
    head = kit.index('var children = [head];')
    purpose = kit.index('if (o.purpose)', head)
    body = kit.index('if (o.body)', purpose)
    footer = kit.index('if (o.footer)', body)
    assert head < purpose < body < footer


def test_normative_empty_state_copy_is_present():
    """Part 347 §347.5's reference empty state explains the consequence."""
    sources = (ROOT / "gui/frontend/surfaces/surface-sources.js").read_text(encoding="utf-8")
    assert ("No references yet. Add a file, an image, a link, or paste text — "
            "runs read these before generating.") in sources
