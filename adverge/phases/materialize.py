"""Materialize a markdown draft into the workspace files verification runs.

The generator speaks markdown; the verifier speaks files. Before this module the
two were joined by a single regex that treated every ```python fence as one
concatenated `src/main.py` and every test as a ```python-tests fence. A live
model that labelled its fences the way people actually do —

    ```python
    # add.py
    def add(a, b): ...
    ```
    ```python
    # test_add.py
    from add import add
    ```

— produced two implementation blocks, zero test files, and a verification run
that failed for a reason the model never caused. This module is the join.

What it guarantees:

*   Every fenced block is classified from three independent signals: the fence
    info string, a declared path (in the info string, the heading above it, or
    the first comment line), and the code itself. A block that looks like a test
    is a test even when its fence says `python`.
*   Declared file names are honoured. `# src/store.py` writes `src/store.py`;
    a test named `test_store.py` writes `tests/test_store.py`.
*   The verifier's canonical entry `src/main.py` always exists when the draft
    contains an implementation. The selected primary module is mirrored there
    and its symbols are importable as `src.main`.
*   Test imports are rewritten to the files that were actually written:
    `from add import add` becomes `from src.add import add` (or `src.main` when
    the symbol lives in the primary module). A test with no import gets an
    explicit import of the symbols it uses — never a star import.
*   Nothing escapes the workspace: absolute paths, `..`, and paths outside the
    project roots are refused and reported, not silently written.
*   The manifest is deterministic and is written beside the draft as
    `materialization.json`, so verification can show what it ran and a reviewer
    can reproduce it.

The parser is deliberately tolerant of layout and strict about identity. It
never invents a test that the draft did not contain; a draft with no tests is
reported as `tests_missing`, which is a true failure, not a materialization one.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

MAX_FILES = 32
MAX_FILE_BYTES = 400_000
MAX_DRAFT_BYTES = 2_000_000

IMPL_INFO = {"python", "py", "python3"}
TEST_INFO = {"python-tests", "python-test", "pytest", "test", "python_tests",
             "py-test", "python-tests:"}
PATH_RE = re.compile(
    r"(?<![\w./-])((?:[\w.-]+/)*[\w.-]+\.(?:py|pyi|ts|tsx|js|jsx|mjs|cjs|go|rs|"
    r"java|kt|rb|sh|bash|sql|md|txt|toml|ya?ml|json|cfg|ini|mod|sum|lock|work))\b")
FENCE_LANG_RE = re.compile(r"^[\w+#.-]+")
TEST_NAME_RE = re.compile(
    r"(?:^|/)(?:"
    r"test_[^/]+\.py|[^/]+_test\.py|tests?/[^/]+\.py|"
    r"test_[^/]+\.(?:ts|tsx|js|jsx|mjs|cjs)|"
    r"[^/]+\.(?:test|spec)\.(?:ts|tsx|js|jsx|mjs|cjs)|"
    r"[^/]+_test\.go|tests?/[^/]+\.(?:go|rs)"
    r")$")
SUPPORT_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".cfg",
                    ".ini", ".sql", ".sh", ".bash", ".mod", ".sum", ".lock",
                    ".work"}
LANG_BY_SUFFIX = {
    ".py": "python", ".pyi": "python", ".ts": "typescript", ".tsx": "typescript",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
    ".cjs": "javascript", ".go": "go", ".rs": "rust", ".java": "java",
    ".kt": "kotlin", ".rb": "ruby", ".sh": "shell", ".bash": "shell",
    ".sql": "sql", ".md": "markdown", ".txt": "text", ".json": "json",
    ".toml": "toml", ".yaml": "yaml", ".yml": "yaml", ".cfg": "config",
    ".ini": "config",
}
_TEST_SHAPE = re.compile(
    r"(?m)^\s*(?:async\s+)?def\s+test_|^\s*class\s+Test|"
    r"^\s*import\s+pytest\b|^\s*from\s+pytest\b|^\s*import\s+unittest\b|"
    r"^\s*(?:describe|it|test)\s*\(|"
    r"from\s+['\"]node:test['\"]|require\(['\"]node:test['\"]\)|"
    r"^\s*func\s+Test[A-Z_]|^\s*package\s+\w+_test\b|"
    r"#\[test\]|#\[cfg\(test\)\]")
_COMMENT_PATH = re.compile(
    r"^\s*(?:#|//|--|;)\s*(?:file[:\s]+)?((?:[\w.-]+/)*[\w.-]+\.\w+)\s*$")
_HEADING_PATH = re.compile(r"^\s*#{1,6}\s*(?:file[:\s]+)?`?([^`\n]+?\.\w+)`?\s*$", re.I)
_BOLD_PATH = re.compile(r"^\s*\*\*([^*\n]+\.\w+)\*\*\s*:?\s*$", re.I)
_IMPORT_FROM = re.compile(
    r"(?m)^(?P<indent>\s*)from\s+(?P<module>[A-Za-z_][\w.]*)\s+import\s+(?P<names>[^\n#]+)")
_IMPORT_BARE = re.compile(
    r"(?m)^(?P<indent>\s*)import\s+(?P<module>[A-Za-z_][\w.]*)\s*(?:#.*)?$")
_IMPORT_DYNAMIC = re.compile(
    r"(?P<prefix>\b(?:importlib\.)?(?:import_module|__import__)\s*\(\s*)"
    r"(?P<quote>['\"])(?P<module>[A-Za-z_][\w.]*)(?P=quote)")


class MaterializeError(RuntimeError):
    """A draft that cannot be turned into files; carries a named code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class Fence:
    info: str
    body: str
    line: int
    context: List[str] = field(default_factory=list)

    @property
    def language(self) -> str:
        match = FENCE_LANG_RE.match(self.info.strip())
        return (match.group(0).lower() if match else "")

    @property
    def declared_path(self) -> Optional[str]:
        return _declared_path(self)


@dataclass
class DraftFile:
    path: str
    text: str
    kind: str            # implementation | test | support
    origin: str          # info-path | heading-path | comment-path | classified
    language: str

    def as_row(self, workspace: Path) -> Dict[str, Any]:
        raw = self.text.encode("utf-8")
        return {
            "path": self.path,
            "kind": self.kind,
            "origin": self.origin,
            "language": self.language,
            "bytes": len(raw),
            "lines": self.text.count("\n") + (0 if self.text.endswith("\n") else 1),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }


def _clean_body(body: str) -> str:
    return body.strip("\n") + ("\n" if body.strip() else "")


def _path_from_text(text: str) -> Optional[str]:
    match = PATH_RE.search(text or "")
    if not match:
        return None
    candidate = match.group(1).strip().strip("`'\"")
    return candidate or None


def _declared_path(fence: Fence) -> Optional[str]:
    """A path the author named for this block, most explicit source first."""
    info = fence.info.strip()
    # ```python title="src/main.py" | ```python src/main.py | ```python:src/main.py
    for token in re.split(r"[\s,]+", info):
        cleaned = token.strip().strip("`'\"")
        cleaned = cleaned.split("=", 1)[-1] if cleaned.lower().startswith(
            ("title=", "file=", "filename=", "path=")) else cleaned
        if PATH_RE.fullmatch(cleaned):
            return cleaned
    # The heading or file line immediately above the fence.
    for line in reversed(fence.context):
        for pattern in (_HEADING_PATH, _BOLD_PATH, _COMMENT_PATH):
            match = pattern.match(line)
            if match:
                path = _path_from_text(match.group(1))
                if path:
                    return path
        if line.strip():
            break
    # A comment on the first non-empty line of the block.
    for line in fence.body.splitlines()[:3]:
        match = _COMMENT_PATH.match(line)
        if match:
            path = _path_from_text(match.group(1))
            if path:
                return path
        if line.strip() and not line.lstrip().startswith(("#", "//", "--", ";")):
            break
    return None


def extract_fences(markdown: str) -> List[Fence]:
    """Every closed or unterminated fence, with the lines that preceded it."""
    fences: List[Fence] = []
    info: Optional[str] = None
    body: List[str] = []
    start = 0
    context: List[str] = []
    recent: List[str] = []
    for number, line in enumerate((markdown or "").splitlines(), 1):
        if line.lstrip().startswith("```"):
            if info is None:
                info = line.lstrip()[3:].strip()
                body = []
                start = number
                context = list(recent[-8:])
            else:
                fences.append(Fence(info=info, body="\n".join(body),
                                    line=start, context=context))
                info = None
                body = []
                recent = []
            continue
        if info is not None:
            body.append(line)
        else:
            if line.strip():
                recent.append(line)
            else:
                recent = []
    if info is not None:
        fences.append(Fence(info=info, body="\n".join(body), line=start,
                            context=context))
    return fences


def _language_for(fence: Fence, path: Optional[str]) -> str:
    if path:
        suffix = Path(path).suffix.lower()
        if suffix in LANG_BY_SUFFIX:
            return LANG_BY_SUFFIX[suffix]
    lang = fence.language
    if lang in IMPL_INFO or lang in TEST_INFO:
        return "python"
    if lang in ("js", "javascript"):
        return "javascript"
    if lang in ("ts", "typescript"):
        return "typescript"
    return lang or "text"


def _looks_like_test(fence: Fence, path: Optional[str]) -> bool:
    info = fence.info.strip().lower()
    if info in TEST_INFO or info.startswith("python-tests"):
        return True
    if path:
        clean = path.replace("\\", "/")
        if TEST_NAME_RE.search(clean) or clean.startswith("tests/"):
            return True
    return bool(_TEST_SHAPE.search(fence.body))


def _looks_like_support(path: Optional[str], language: str) -> bool:
    if path:
        return Path(path).suffix.lower() in SUPPORT_SUFFIXES
    return language in ("markdown", "text", "json", "yaml", "toml", "sql", "shell")


def classify(fence: Fence) -> Tuple[str, Optional[str], str, str]:
    """Return ``(kind, path, origin, language)`` for one fence."""
    path = fence.declared_path
    origin = "classified"
    if path:
        origin = "declared-path"
    language = _language_for(fence, path)
    if _looks_like_support(path, language):
        return "support", path, origin, language
    if _looks_like_test(fence, path):
        return "test", path, origin, language
    if fence.info.strip().lower() in IMPL_INFO or language in (
            "python", "javascript", "typescript", "go", "rust"):
        return "implementation", path, origin, language
    # An unlabelled or unknown-language block that parses as Python is still
    # implementation; a bare JSON block is not.
    try:
        ast.parse(_strip_leading_comment_path(fence.body))
    except SyntaxError:
        return "support", path, origin, language
    return "implementation", path, origin, language


def _strip_leading_comment_path(body: str) -> str:
    lines = body.splitlines()
    while lines and lines[0].lstrip().startswith(("#", "//", "--", ";")):
        lines.pop(0)
    return "\n".join(lines)


def _safe_relative(path: str, *, kind: str, language: str = "python") -> str:
    """Normalise a declared path into the workspace, or refuse it.

    Implementation lives under ``src/`` unless the author already named a
    project-relative path. Python tests live under ``tests/``; a Go test lives
    beside the package it exercises (``src/foo_test.go``), because ``go test``
    will not compile a test package that cannot see the implementation. Other
    tests live under ``tests/``. Support files keep their declared location
    when it is safe.
    """
    raw = str(path or "").replace("\\", "/").strip().lstrip("/")
    if not raw or raw.startswith("~") or ":" in raw:
        raise MaterializeError("unsafe_path", "refusing absolute or drive path %r" % path)
    parts = [part for part in raw.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        raise MaterializeError("unsafe_path", "refusing parent traversal in %r" % path)
    if any(part.startswith(".") and part not in (".env",) for part in parts[:-1]):
        raise MaterializeError("unsafe_path", "refusing hidden directory in %r" % path)
    name = parts[-1]
    if kind == "test":
        if language == "go":
            # A single-module draft keeps the documented `src/` placement; a
            # declared module directory (`alpha/foo_test.go`) keeps its package
            # directory so a multi-module workspace can compile it.
            if parts[0] in ("src", "tests"):
                return ("src/" if parts[0] != "src" else "") + name
            return "/".join(parts)
        if language == "rust" and len(parts) > 2:
            # `crates/alpha/tests/it.rs` is an integration test for that crate;
            # moving it to `tests/` would leave the crate's public API untested
            # and the file unable to see its dependency.
            return "/".join(parts)
        if parts[0] == "tests":
            return "/".join(parts)
        return "tests/" + name
    if kind == "implementation":
        if parts[0] == "src":
            return "/".join(parts)
        if language == "go" and len(parts) > 1:
            # A declared Go package directory is a real module/package path; a
            # bare file name still lands in the canonical `src/`.
            return "/".join(parts)
        if language == "rust" and ("src" in parts[:-1] or len(parts) > 2):
            # A declared crate path (`crates/alpha/src/lib.rs`, `alpha/src/x.rs`)
            # is the layout the model chose. Re-rooting it under `src/` breaks
            # every `mod` path and hides the crate from cargo.
            return "/".join(parts)
        return "src/" + "/".join(parts)
    return "/".join(parts)


def _module_name(path: str) -> str:
    clean = path[:-3] if path.endswith(".py") else path
    return clean.replace("/", ".")


def _top_level_symbols(text: str) -> List[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    names: List[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    names.append(target.id)
    return names


def _symbol_map(files: Sequence[DraftFile]) -> Dict[str, str]:
    """symbol -> importable module (``src.add``), for import injection."""
    mapping: Dict[str, str] = {}
    for item in files:
        if item.kind != "implementation" or not item.path.endswith(".py"):
            continue
        module = _module_name(item.path)
        if module.startswith("src."):
            module = module
        elif not module.startswith("src"):
            module = "src." + module
        for symbol in _top_level_symbols(item.text):
            mapping.setdefault(symbol, module)
    return mapping


def _rewrite_imports(text: str, files: Sequence[DraftFile],
                     aliases: Mapping[str, str] | None = None,
                     primary_module: str = "src.main") -> str:
    """Point a test's imports at the modules that were written.

    ``aliases`` maps a declared module or basename (``add``) to the module that
    actually exists (``src.main`` when a single implementation was normalised).
    Only names the draft actually defined are rewritten; an unknown module is
    left alone (it may be the standard library) and pytest will report it.
    """
    aliases = dict(aliases or {})
    modules = {_module_name(item.path): item.path for item in files
               if item.kind == "implementation" and item.path.endswith(".py")}
    by_basename: Dict[str, str] = {}
    for module in modules:
        if module not in aliases:
            by_basename.setdefault(module.split(".")[-1], module)
    symbols = _symbol_map(files)

    def replacement(module: str) -> Optional[str]:
        if module in aliases:
            return aliases[module]
        clean = module.split(".")[0]
        if module in modules:
            return module
        if module.startswith("src.") and module[4:] in aliases:
            return aliases[module[4:]]
        if clean in aliases:
            return aliases[clean]
        if module in ("main", "solution", "src.main"):
            return primary_module
        if module.startswith("src.") and module[4:] in by_basename:
            return by_basename[module[4:]]
        if clean in by_basename:
            return by_basename[clean]
        if clean in ("main", "solution"):
            return primary_module
        return None

    def from_sub(match: "re.Match[str]") -> str:
        target = replacement(match.group("module"))
        if not target:
            return match.group(0)
        names = match.group("names")
        indent = match.group("indent")
        return "%sfrom %s import %s" % (indent, target, names)

    def bare_sub(match: "re.Match[str]") -> str:
        target = replacement(match.group("module"))
        if not target:
            return match.group(0)
        return "%simport %s" % (match.group("indent"), target)

    text = _IMPORT_FROM.sub(from_sub, text)
    text = _IMPORT_BARE.sub(bare_sub, text)

    def dynamic_sub(match: "re.Match[str]") -> str:
        target = replacement(match.group("module"))
        if not target:
            return match.group(0)
        return "%s%s%s%s" % (match.group("prefix"), match.group("quote"),
                             target, match.group("quote"))

    text = _IMPORT_DYNAMIC.sub(dynamic_sub, text)
    text = _drop_unused_test_imports(text)
    if re.search(r"(?m)^\s*(?:from\s+\S+\s+import|import\s+\S+)", text):
        return text
    # No import at all: a generated test often calls the name directly. Inject
    # an explicit import of the symbols the implementation defines and the test
    # actually uses. Never a star import (ruff F403 and mypy both reject it).
    used = {symbol for symbol in symbols if re.search(
        r"(?<![\w.])%s\s*\(" % re.escape(symbol), text)}
    if not used:
        return text
    ordered = sorted(used)
    runs: Dict[str, List[str]] = {}
    for symbol in ordered:
        runs.setdefault(symbols[symbol], []).append(symbol)
    header = "\n".join("from %s import %s" % (module, ", ".join(names))
                       for module, names in sorted(runs.items()))
    return header + "\n\n" + text


def _drop_unused_test_imports(text: str) -> str:
    """Remove an unused `import pytest`/`import unittest` line from a test.

    A model routinely writes `import pytest` and then uses only plain asserts.
    Ruff reports F401 and the verification gate fails a correct solution for a
    line that has no behaviour. Only these two imports are touched, only when
    the module name is not referenced anywhere else, and only in test files —
    this is not a general unused-import pass and it never edits implementation
    code.
    """
    for module in ("pytest", "unittest"):
        if re.search(r"(?<![\w.])%s\s*\." % module, text):
            continue
        text = re.sub(r"(?m)^\s*import\s+%s\s*$\n?" % module, "", text)
    return text


def _primary(files: Sequence[DraftFile]) -> Optional[DraftFile]:
    impls = [item for item in files if item.kind == "implementation"]
    if not impls:
        return None
    named_main = [item for item in impls if Path(item.path).name == "main.py"]
    if named_main:
        return named_main[0]
    return max(impls, key=lambda item: (len(_top_level_symbols(item.text)), len(item.text)))


def parse_draft(markdown: str) -> List[DraftFile]:
    """Classify every fence; merge unnamed blocks into the canonical files."""
    fences = extract_fences(markdown)
    if not fences:
        if (markdown or "").strip():
            raise MaterializeError(
                "no_fences",
                "the draft is prose with no fenced code; nothing can be materialized")
        raise MaterializeError("empty_draft", "the draft is empty")
    items: List[DraftFile] = []
    unnamed_impl: List[Fence] = []
    unnamed_tests: List[Fence] = []
    for fence in fences:
        if not fence.body.strip():
            continue
        kind, path, origin, language = classify(fence)
        if kind == "implementation" and not path:
            unnamed_impl.append(fence)
            continue
        if kind == "test" and not path:
            unnamed_tests.append(fence)
            continue
        if kind == "support" and not path:
            # An explanatory text block with no file name is not a file. The
            # earlier version wrote it to the workspace root and crashed on a
            # directory; a support block with no path is skipped, not invented.
            continue
        safe = _safe_relative(path or "file.txt", kind=kind, language=language)
        items.append(DraftFile(path=safe, text=_clean_body(fence.body),
                               kind=kind, origin=origin, language=language))
    if unnamed_impl:
        items.append(DraftFile(
            path="src/main.py",
            text="\n\n".join(_clean_body(f.body) for f in unnamed_impl),
            kind="implementation", origin="unlabelled-implementation",
            language="python"))
    if unnamed_tests:
        items.append(DraftFile(
            path="tests/test_main.py",
            text="\n\n".join(_clean_body(f.body) for f in unnamed_tests),
            kind="test", origin="unlabelled-test", language="python"))
    if not items:
        raise MaterializeError("no_code", "no non-empty code block was found")
    if len(items) > MAX_FILES:
        raise MaterializeError("too_many_files",
                               "the draft declares %d files (limit %d)"
                               % (len(items), MAX_FILES))
    # Merge duplicate paths: implementation blocks for one file concatenate;
    # test blocks for one file concatenate. A duplicate that disagrees about
    # kind keeps the first classification and reports it.
    merged: Dict[Tuple[str, str], DraftFile] = {}
    for item in items:
        key = (item.path, item.kind)
        if key in merged:
            merged[key].text = merged[key].text.rstrip() + "\n\n" + item.text.lstrip()
            continue
        merged[key] = item
    return list(merged.values())


def _reexport_shim(primary: DraftFile) -> str:
    """A lint-clean `src/main.py` that executes the chosen primary module."""
    symbols = _top_level_symbols(primary.text)
    module = primary.path[:-3] if primary.path.endswith(".py") else primary.path
    if module.startswith("src/"):
        module = module[len("src/"):]
    module = module.replace("/", ".")
    if symbols:
        body = "from .%s import %s\n\n__all__ = [%s]\n" % (
            module, ", ".join(symbols),
            ", ".join('"%s"' % name for name in symbols))
    else:
        body = "from . import %s as _primary  # noqa: F401\n\n__all__ = []\n" % module
    return body


def materialize(workspace: Path | str, markdown: str,
                *, write_manifest: bool = True) -> Dict[str, Any]:
    """Write every materialized file into ``workspace`` and return the manifest.

    The verifier gates on `src/main.py`. A single-module draft is written there
    even when the model named it `add.py`: the name is recorded as
    `declared_path`, tests that imported `add` are rewritten to `src.main`, and
    the module is measured once. A multi-module draft keeps every declared file;
    if none is `main.py`, a small explicit re-export shim is generated so the
    canonical entry exists without duplicating the code (a duplicate halved the
    measured line coverage of a correct draft and failed the gate).
    """
    workspace = Path(workspace)
    raw = str(markdown or "")
    if len(raw.encode("utf-8")) > MAX_DRAFT_BYTES:
        raise MaterializeError("draft_too_large",
                               "the draft exceeds %d bytes" % MAX_DRAFT_BYTES)
    files = parse_draft(raw)
    impls = [item for item in files if item.kind == "implementation"]
    if not impls:
        raise MaterializeError("no_implementation",
                               "the draft contains no implementation block")
    written: List[DraftFile] = [item for item in files if item.kind != "implementation"]
    aliases: Dict[str, str] = {}
    declared_paths: Dict[str, str] = {}
    python_only = all(item.language == "python" for item in impls)
    primary_path = "src/main.py"
    if len(impls) == 1 and python_only:
        item = impls[0]
        declared_paths["src/main.py"] = item.path
        aliases[_module_name(item.path)] = "src.main"
        aliases[_module_name(item.path).split(".")[-1]] = "src.main"
        written.append(DraftFile(path="src/main.py", text=item.text,
                                 kind="implementation", origin=item.origin,
                                 language=item.language))
        # The draft's declared path stays importable. A test may load that
        # path directly (importlib.util.spec_from_file_location) rather than
        # importing the module name, so a pure alias map cannot help it.
        compat_paths = []
        if item.path != "src/main.py" and item.path.endswith(".py"):
            # The parser normalises a flat `hello.py` to `src/hello.py`; a test
            # that loads the file by path still looks for the flat name. Do not
            # also write `src/hello.py`: the canonical file is `src/main.py`.
            if item.path.startswith("src/") and item.path.count("/") == 1:
                compat_paths.append(item.path[len("src/"):])
            else:
                compat_paths.append(item.path)
        for compat_path in dict.fromkeys(compat_paths):
            written.append(DraftFile(
                path=compat_path,
                text="from src.main import *  # noqa: F401,F403\n",
                kind="implementation", origin="compat-shim",
                language="python"))
            declared_paths[compat_path] = compat_path
    else:
        for item in impls:
            written.append(item)
            if item.language == "python":
                module = _module_name(item.path)
                aliases[module] = module
                aliases.setdefault(module.split(".")[-1], module)
        # A re-export shim is a Python device. A TypeScript/Go/Rust project
        # keeps its own entry file; inventing `src/main.py` for it would write
        # Python syntax into a non-Python project.
        if python_only and not any(item.path == "src/main.py" for item in impls):
            primary = _primary(impls)
            assert primary is not None
            shim = DraftFile(path="src/main.py", text=_reexport_shim(primary),
                             kind="implementation", origin="reexport-shim",
                             language="python")
            written.append(shim)
            declared_paths["src/main.py"] = primary.path
        elif not python_only:
            primary = _primary(impls)
            assert primary is not None
            primary_path = primary.path

    (workspace / "src").mkdir(parents=True, exist_ok=True)
    (workspace / "tests").mkdir(parents=True, exist_ok=True)
    (workspace / "src" / "__init__.py").write_text("", encoding="utf-8")
    (workspace / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (workspace / "conftest.py").write_text(
        "import pathlib\nimport sys\n\n"
        "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))\n",
        encoding="utf-8")

    rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []
    for item in written:
        target = workspace / item.path
        try:
            resolved = target.resolve()
            if workspace.resolve() not in (resolved, *resolved.parents):
                raise MaterializeError("unsafe_path", "%s escapes the workspace" % item.path)
        except OSError as exc:
            errors.append({"path": item.path, "code": "unwritable", "detail": str(exc)})
            continue
        data = item.text.encode("utf-8")
        if len(data) > MAX_FILE_BYTES:
            errors.append({"path": item.path, "code": "file_too_large",
                           "detail": "%d bytes" % len(data)})
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if item.origin == "compat-shim":
            # A symlink keeps the declared path byte-identical to the canonical
            # entry while leaving only one implementation body to measure.
            try:
                target.symlink_to(Path("src/main.py"))
            except OSError:
                target.write_bytes(data)
        else:
            target.write_bytes(data)
        row = item.as_row(workspace)
        if item.path in declared_paths:
            row["declared_path"] = declared_paths[item.path]
        if item.origin in ("reexport-shim", "compat-shim"):
            row["derived"] = True
        rows.append(row)

    # Tests are rewritten against the files that were actually written.
    for item in written:
        if item.kind != "test":
            continue
        target = workspace / item.path
        if not target.exists():
            continue
        original = target.read_text(encoding="utf-8")
        rewritten = _rewrite_imports(original, written, aliases=aliases)
        if rewritten != original:
            target.write_text(rewritten, encoding="utf-8")
            for row in rows:
                if row["path"] == item.path:
                    raw_bytes = rewritten.encode("utf-8")
                    row["bytes"] = len(raw_bytes)
                    row["sha256"] = hashlib.sha256(raw_bytes).hexdigest()
                    row["imports_rewritten"] = True

    if python_only and not (workspace / "src" / "main.py").exists():
        raise MaterializeError("no_implementation",
                               "no implementation file was written")
    if not python_only and not any((workspace / item.path).exists()
                                   for item in impls):
        raise MaterializeError("no_implementation",
                               "no implementation file was written")

    manifest = {
        "ok": not errors,
        "primary": primary_path,
        "language": "python" if python_only else impls[0].language,
        "files": sorted(rows, key=lambda row: row["path"]),
        "tests": sorted(row["path"] for row in rows if row["kind"] == "test"),
        "implementations": sorted(row["path"] for row in rows
                                  if row["kind"] == "implementation"
                                  and not row.get("derived")),
        "tests_missing": not any(row["kind"] == "test" for row in rows),
        "errors": errors,
    }
    if write_manifest:
        (workspace / "materialization.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest
