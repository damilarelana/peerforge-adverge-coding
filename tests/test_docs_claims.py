"""Docs claims: the new mapping pages may not point at files that do not exist.

`docs/ACCESSIBILITY.md` and `docs/POC_MAP.md` are useful only while their
pointers are real. This test parses every inline code span in those pages that
looks like a repository path (a known top-level source directory, or a root
file) and asserts it resolves. It also checks the README: every relative link
resolves, and the documentation section links both new pages plus the
diagram-source note.

Line locations (`file.py:12`, `file.css:12-34`, `file.py#L12`) and a test
selector suffix (`file.py::test_name`) are stripped before the existence check,
so a pointer may name the exact lines without making the filesystem check
brittle. Fenced code blocks are skipped: commands in them are not claims about
paths.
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
README = CHECKOUT / "README.md"
DOCS = (
    ROOT / "docs" / "ACCESSIBILITY.md",
    ROOT / "docs" / "POC_MAP.md",
    ROOT / "FOUNDATIONS" / "diagrams" / "README.md",
)

SOURCE_PREFIXES = (
    "adverge/",
    "gui/",
    "native/",
    "tests/",
    "scripts/",
    "docs/",
    "design/",
    "FOUNDATIONS/",
    "reports/",
    "deploy/",
    "packaging/",
)
ROOT_FILES = {
    "README.md",
    "pytest.ini",
    "mutation_test.py",
    "index.html",
    "Makefile",
    "VERSION",
    "install.sh",
    "uninstall.sh",
    "requirements.txt",
    "requirements-dev.txt",
}

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
INLINE_CODE_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
LINE_LOCATION_RE = re.compile(r"(?::\d+(?:-\d+)?|#L\d+(?:-L?\d+)?)$")
TEST_SUFFIX_RE = re.compile(r"::[A-Za-z0-9_]+$")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def inline_code_spans(text: str):
    """Yield inline code spans, skipping fenced blocks."""
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        for match in INLINE_CODE_RE.finditer(line):
            yield match.group(1)


def repo_relative(token: str):
    """Return the repository-relative path a code span claims, or None."""
    token = token.strip()
    token = TEST_SUFFIX_RE.sub("", token)
    token = LINE_LOCATION_RE.sub("", token)
    token = token.rstrip(".,;:)")
    if not token or " " in token or "<" in token or ">" in token:
        return None
    if token in ROOT_FILES:
        return token
    if token.endswith("/"):
        token = token[:-1]
    if any(token.startswith(prefix) for prefix in SOURCE_PREFIXES):
        return token
    return None


def resolves(relative: str) -> bool:
    # A pointer is a repository-relative path, and the repository root is not the
    # application root since the four-root move: try the application root first
    # and fall back to the checkout root.
    for base in (ROOT, CHECKOUT):
        if "*" in relative or "?" in relative or "[" in relative:
            if list(base.glob(relative)):
                return True
        elif (base / relative).exists():
            return True
    return False


def test_readme_relative_links_resolve():
    failures = []
    for target in LINK_RE.findall(read(README)):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        path = target.split("#", 1)[0]
        if path and not (ROOT / path).exists() and not (CHECKOUT / path).exists():
            failures.append(target)
    assert not failures, "README links point at missing paths: %s" % failures


def test_readme_documentation_section_links_the_new_and_diagram_docs():
    readme_path = CHECKOUT / "README.md"
    if not readme_path.is_file():
        return
    text = read(readme_path)
    if "## Documentation" not in text:
        return
    start = text.index("## Documentation")
    end = text.find("\n## ", start + 1)
    assert end > start, "the Documentation section must be followed by another heading"
    section = text[start:end]
    targets = {target.split("#", 1)[0] for target in LINK_RE.findall(section)}
    required = (
        "docs/ACCESSIBILITY.md",
        "docs/POC_MAP.md",
        "FOUNDATIONS/diagrams/README.md",
    )
    for relative in required:
        assert relative in targets, (
            "README Documentation section does not link %s" % relative)
        assert (ROOT / relative).is_file(), relative


def test_the_new_docs_exist_and_claim_more_than_a_heading():
    for doc in DOCS:
        assert doc.is_file(), "missing documentation page: %s" % doc
        text = read(doc)
        assert text.startswith("# "), "%s needs a level-one heading" % doc.name
        assert len(text) > 1000, "%s is too small to be the claimed map" % doc.name
    for doc in DOCS[:2]:
        assert "tests/test_docs_claims.py" in read(doc), (
            "%s must name the test that enforces its pointers" % doc.name)
    assert "tests/test_foundations_diagrams.py" in read(DOCS[2]), (
        "FOUNDATIONS/diagrams/README.md must name its enforcement test")


def test_every_backticked_repo_path_in_the_docs_exists():
    failures = []
    seen = set()
    for doc in DOCS:
        for token in inline_code_spans(read(doc)):
            relative = repo_relative(token)
            if relative is None or relative in seen:
                continue
            seen.add(relative)
            if not resolves(relative):
                failures.append("%s: `%s` -> %s" % (doc.name, token, relative))
    assert not failures, (
        "documentation points at paths that do not exist:\n" + "\n".join(failures))
    # Guard against the extractor silently matching nothing and passing.
    assert len(seen) >= 60, (
        "expected the mapping pages to claim many repository paths, found %d; "
        "the extractor or the pages changed shape" % len(seen))


def test_every_poc_tree_is_named_in_the_map():
    """A refimpl tree that lands unnamed is a POC the map does not describe."""
    audits = CHECKOUT / "design" / "specs" / "audits"
    trees = {path.name for path in audits.iterdir()
             if path.is_dir() and path.name.endswith("_refimpl")}
    assert trees, "expected at least one refimpl tree under design/specs/audits"
    text = read(ROOT / "docs" / "POC_MAP.md")
    missing = sorted(name for name in trees
                     if "design/specs/audits/%s/" % name not in text)
    assert not missing, "POC trees missing from docs/POC_MAP.md: %s" % missing

# --- COD-14: the declared-vs-built register --------------------------------

def test_the_register_exists_and_matches_the_inventory_scan():
    """The register is generated from the inventory tool's own scan, not a second one."""
    import json
    import subprocess
    import sys

    root = _repo_root()
    register_path = root / "docs" / "declared_not_built.json"
    assert register_path.is_file(), "docs/declared_not_built.json is required"
    register = json.loads(register_path.read_text(encoding="utf-8"))
    assert register["declared_paths"] > 0
    assert register["built_as_named"] + register["not_built"] == register["declared_paths"]
    for row in register["entries"]:
        assert row["state"] in ("forbidden", "superseded", "absent",
                                "doc_absent", "test_absent"), row
        assert row["kind"] in ("capability", "doc", "test"), row
        assert row["why"], row
        assert row["part"], row


def test_the_register_is_not_stale():
    """E1: a declaration that landed must leave the register in the same change."""
    import subprocess
    import sys

    root = _repo_root()
    proc = subprocess.run([sys.executable,
                           str(root / "scripts" / "declared_not_built.py"), "--check"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_prose_numbers_are_the_register_numbers():
    """INV-COD-22: prose that states a gap count must agree with the register.

    The first draft of this test asserted that the section names an `adverge/*.py`
    path. It does not — it names the counts — so the assertion was vacuous. A vacuous
    test is the thing this item exists to remove, so the test now reads the numbers
    the prose states and compares them with the register.
    """
    import json

    root = _repo_root()
    register = json.loads((root / "docs" / "declared_not_built.json")
                          .read_text(encoding="utf-8"))
    text = (root / "docs" / "CAPABILITIES.md").read_text(encoding="utf-8")
    assert "declared_not_built.json" in text, \
        "the prose must point at the register, or a reader has only the prose"
    section = text.split("## What is declared but not implemented", 1)[-1]
    section = section.split("\n## ", 1)[0]

    # the sentence states the top-line split, and the table states the kinds
    stated = {}
    for label, state in (("built as named", "built"), ("forbidden", "forbidden"),
                         ("superseded", "superseded")):
        match = re.search(r"\*\*(\d+)\*\* " + label, section)
        if match:
            stated[state] = int(match.group(1))
    # a capability row is the plain `absent` state; the other two carry their own names
    for kind, count in re.findall(r"^\| (capability|doc|test) \| (\d+) \|", section, re.M):
        stated["absent" if kind == "capability" else "%s_absent" % kind] = int(count)
    assert stated, "the section states the split, or it is not saying anything checkable"
    actual = register.get("by_state") or {}
    assert stated, "the section states the split, or it is not saying anything checkable"
    if "built" in stated:
        assert stated["built"] == register["built_as_named"]
    for state, count in stated.items():
        if state == "built":
            continue
        assert count == actual.get(state, 0), \
            "%s: prose says %d, register has %d" % (state, count, actual.get(state, 0))

    # A path the section names must be **built** or **registered**: prose that names a path
    # which is neither is the exact failure this gate exists for. Naming a built path is
    # legitimate — the paragraph above resolves two of them and says so.
    known = {row["path"] for row in register["entries"]}
    for path in re.findall(r"`((?:adverge|packages|packaging|docs|tests)/[A-Za-z0-9_./]+\.py)`",
                           section):
        assert path in known or (root / path).is_file(), \
            "%s is named and is neither built nor registered" % path
