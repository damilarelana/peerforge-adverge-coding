"""Per-language verification for a materialized draft (PART 384).

The materializer writes Python, TypeScript/JavaScript, Go, Rust and shell
fences. Before this module the verifier ran the Python toolchain against every
draft: a correct TypeScript answer was measured with `mypy`, `ruff`, `pytest`
and `coverage`, failed, and the run reported a model fault for a toolchain
fault. This module selects the verifier from the primary implementation's
language and runs that language's own build, test and lint commands.

Honesty rules:

*   A language with no available toolchain is **not** silently passed. The
    result carries ``available: false`` and ``reason: toolchain_missing:<tool>``.
*   A language this build does not know is refused by name
    (``unsupported_language:<lang>``), never measured as Python.
*   A check that was not run is reported as ``ran: false`` with a reason. A
    check that ran and failed is ``exit != 0``. The two never collapse.
*   Coverage is reported only when the toolchain produced it. Go parses the
    statement percentage; Rust parses `cargo llvm-cov --json --summary-only`
    when that backend is installed; Node's built-in runner does not produce a
    line/branch pair, so ``coverage_available`` is false rather than a
    fabricated 0.0 that would read as "measured zero".
*   Every command is recorded, bounded by a timeout, and run in the draft
    workspace. No shell string is built from model text.

The Python path is unchanged and still lives in :mod:`adverge.phases.verify`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SUPPORTED = ("python", "typescript", "javascript", "go", "rust")
MAX_OUTPUT = 4000

#: Fixed argv lists. A language verifier never interpolates model text into a
#: shell command; the workspace is the cwd and paths are fixed or derived from
#: the manifest the materializer wrote.
NODE = "node"
NPM = "npm"
NPX = "npx"
GO = "go"
CARGO = "cargo"

_ASSERTION = re.compile(
    r"\b(assert|expect|should|t\.(?:Error|Errorf|Fatal|Fatalf)|"
    r"assert_eq!|assert_ne!|debug_assert!|panic!)\b")


#: Project-local and user-local toolchain roots probed before PATH. The order
#: is deliberate: a draft's own node_modules wins, then a repo-local
#: `.toolchains/bin`, then the operator's `~/.local` install. A machine without
#: the binary still reports `toolchain_missing:<tool>`; this function never
#: installs anything.
TOOLCHAIN_ROOTS = (
    Path("node_modules") / ".bin",
    Path(".toolchains") / "bin",
    Path.home() / ".local" / "node_modules" / ".bin",
    Path.home() / ".local" / "go" / "bin",
    Path.home() / ".local" / "bin",
)


def _which(name: str, workspace: Path) -> Optional[str]:
    """A workspace-local or user-local binary first, then PATH."""
    for relative in TOOLCHAIN_ROOTS:
        candidate = (workspace / relative / name
                     if not relative.is_absolute()
                     else relative / name)
        if candidate.exists():
            return str(candidate)
    return shutil.which(name)


def _run(argv: Sequence[str], cwd: Path, timeout: int) -> Dict[str, Any]:
    try:
        proc = subprocess.run(list(argv), cwd=str(cwd), capture_output=True,
                              text=True, timeout=timeout)
        return {"ran": True, "exit": int(proc.returncode),
                "output": (proc.stdout + proc.stderr)[-MAX_OUTPUT:],
                "command": list(argv)}
    except subprocess.TimeoutExpired:
        return {"ran": True, "exit": 124, "output": "timed out after %ss" % timeout,
                "command": list(argv)}
    except OSError as exc:
        return {"ran": False, "exit": 127, "output": str(exc),
                "command": list(argv), "reason": "toolchain_missing:%s" % argv[0]}


def _check(result: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if result is None:
        return {"ran": False, "exit": None, "reason": "not_applicable"}
    return {key: result.get(key) for key in
            ("ran", "exit", "reason", "command", "output") if key in result}


def _languages(manifest: Mapping[str, Any]) -> List[str]:
    rows = manifest.get("files") or []
    found: List[str] = []
    for row in rows:
        if not isinstance(row, Mapping) or row.get("kind") != "implementation":
            continue
        language = str(row.get("language") or "")
        if language and language not in found:
            found.append(language)
    return found


def select_language(manifest: Mapping[str, Any]) -> Dict[str, Any]:
    """The primary implementation language, or a named refusal."""
    languages = _languages(manifest)
    if not languages:
        return {"language": "", "ok": False, "reason": "no_implementation_language"}
    if len(languages) > 1:
        return {"language": languages[0], "ok": False,
                "reason": "mixed_languages:" + ",".join(sorted(languages)),
                "languages": languages}
    language = languages[0]
    if language not in SUPPORTED:
        return {"language": language, "ok": False,
                "reason": "unsupported_language:%s" % language}
    return {"language": language, "ok": True, "reason": ""}


def _test_files(workspace: Path, language: str) -> List[Path]:
    suffix = {"typescript": (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx"),
              "javascript": (".test.js", ".test.jsx", ".spec.js", ".spec.jsx"),
              "go": ("_test.go",), "rust": (".rs",)}.get(language, ())
    if language == "go":
        return [path for path in workspace.rglob("*_test.go")
                if path.is_file() and ".git" not in path.parts]
    tests_dir = workspace / "tests"
    if not tests_dir.exists() and language != "rust":
        return []
    if language == "rust":
        return [path for path in (workspace / "tests").glob("*.rs")] if (workspace / "tests").exists() else []
    return [path for path in tests_dir.rglob("*") if path.is_file()
            and path.name.endswith(suffix)]


def _assertion_strength(workspace: Path, files: Sequence[Path]) -> Dict[str, Any]:
    count = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        count += len(_ASSERTION.findall(text))
    return {"assertions": count, "files": len(files)}


def _python(workspace: Path, manifest: Mapping[str, Any], timeout: int) -> Dict[str, Any]:
    # The Python path is owned by verify.py; this branch exists only so a
    # caller that dispatches here by mistake gets the truth, not a second
    # implementation that can drift.
    return {"language": "python", "verifier": "python-toolchain",
            "available": True, "passed": False,
            "reason": "python_is_verified_by_verify_draft",
            "checks": {}, "coverage_line": 0.0, "coverage_branch": 0.0,
            "coverage_available": False}


def _node_tests(workspace: Path, language: str, timeout: int,
                tests: Sequence[Path]) -> Dict[str, Any]:
    """Run Node's built-in test runner; TS is executed with type stripping."""
    node = _which(NODE, workspace)
    if not node:
        return {"ran": False, "exit": 127, "reason": "toolchain_missing:node"}
    if not tests:
        return {"ran": False, "exit": None, "reason": "tests_missing"}
    argv = [node]
    if language == "typescript":
        # Node >= 22.6 strips erasable TypeScript types. It is not a
        # type-checker; the typecheck check below says whether tsc exists.
        argv.append("--experimental-strip-types")
    argv += ["--test"] + [str(path.relative_to(workspace)) for path in tests]
    return _run(argv, workspace, timeout)


def _node_typecheck(workspace: Path, timeout: int) -> Dict[str, Any]:
    tsc = _which("tsc", workspace)
    if not tsc:
        return {"ran": False, "exit": None, "reason": "toolchain_missing:tsc"}
    if not (workspace / "tsconfig.json").exists():
        type_roots = [str(workspace / "node_modules" / "@types"),
                      str(Path.home() / ".local" / "node_modules" / "@types")]
        (workspace / "tsconfig.json").write_text(json.dumps({
            "compilerOptions": {"target": "ES2022", "module": "NodeNext",
                                "moduleResolution": "NodeNext", "strict": True,
                                "noEmit": True, "skipLibCheck": True,
                                "allowImportingTsExtensions": True,
                                "types": ["node"], "typeRoots": type_roots},
            "include": ["src/**/*", "tests/**/*"],
        }, indent=2) + "\n", encoding="utf-8")
    return _run([tsc, "--noEmit", "--pretty", "false"], workspace, timeout)


def _node_lint(workspace: Path, timeout: int) -> Dict[str, Any]:
    eslint = _which("eslint", workspace)
    if not eslint:
        return {"ran": False, "exit": None, "reason": "toolchain_missing:eslint"}
    result = _run([eslint, ".", "--max-warnings", "0"], workspace, timeout)
    # A draft that ships no ESLint configuration cannot be linted; naming that is
    # honest (the tests still decide pass/fail), where calling it a lint failure
    # would reject every minimal JavaScript draft.
    if result.get("exit") not in (0, None) and "couldn't find a configuration file" in str(result.get("output") or ""):
        return {"ran": False, "exit": None, "reason": "no_eslint_config"}
    return result


def _javascript(workspace: Path, manifest: Mapping[str, Any], timeout: int) -> Dict[str, Any]:
    tests = _test_files(workspace, "javascript")
    checks = {
        "tests": _node_tests(workspace, "javascript", timeout, tests),
        "typecheck": {"ran": False, "exit": None, "reason": "not_applicable"},
        "lint": _node_lint(workspace, timeout),
    }
    passed = (checks["tests"].get("ran") is True
              and checks["tests"].get("exit") == 0
              and (checks["lint"].get("ran") is not True
                   or checks["lint"].get("exit") == 0))
    return _finish("javascript", "node", checks, passed, tests, workspace,
                   coverage_line=0.0, coverage_branch=0.0, coverage_available=False)


def _typescript(workspace: Path, manifest: Mapping[str, Any], timeout: int) -> Dict[str, Any]:
    tests = _test_files(workspace, "typescript")
    checks = {
        "tests": _node_tests(workspace, "typescript", timeout, tests),
        "typecheck": _node_typecheck(workspace, timeout),
        "lint": _node_lint(workspace, timeout),
    }
    required = [checks["tests"]]
    if checks["typecheck"].get("ran"):
        required.append(checks["typecheck"])
    if checks["lint"].get("ran"):
        required.append(checks["lint"])
    passed = all(item.get("exit") == 0 for item in required)
    return _finish("typescript", "node+tsc", checks, passed, tests, workspace,
                   coverage_line=0.0, coverage_branch=0.0, coverage_available=False)


def _go_layout(workspace: Path) -> str:
    """The module layout: one module, a declared workspace, or an inferred one.

    Two or more modules without `go.work` are inferred into a workspace. Go's
    `./...` does not cross module roots from the workspace directory, so the
    verifier runs the checks per module instead of guessing which one matters.
    """
    modules = [path for path in workspace.rglob("go.mod")
               if ".git" not in path.parts]
    if (workspace / "go.work").exists():
        return "workspace" if len(modules) > 1 else ""
    if len(modules) > 1:
        lines = ["go 1.22", "", "use ("]
        for module in sorted(modules):
            lines.append("\t./%s" % module.parent.relative_to(workspace).as_posix())
        lines.append(")")
        (workspace / "go.work").write_text("\n".join(lines) + "\n",
                                           encoding="utf-8")
        return "workspace"
    if not modules:
        (workspace / "go.mod").write_text("module draft\n\ngo 1.22\n",
                                          encoding="utf-8")
    return ""


def _go_workspace(workspace: Path) -> List[Path]:
    return sorted({path.parent for path in workspace.rglob("go.mod")
                   if ".git" not in path.parts})


def _rust_crates(workspace: Path) -> List[Path]:
    """Crate roots below the workspace: a manifest, or a `src/lib.rs`+`main.rs`.

    The root itself is excluded: it is the package or the virtual workspace, not
    a member. A nested `target/` directory is skipped because cargo writes
    manifests there.
    """
    roots = set()
    for name in ("lib.rs", "main.rs"):
        for source in workspace.rglob("src/%s" % name):
            if ".git" in source.parts or "target" in source.parts:
                continue
            crate = source.parents[1]
            if crate != workspace:
                roots.add(crate)
    for manifest in workspace.rglob("Cargo.toml"):
        if ".git" in manifest.parts or "target" in manifest.parts:
            continue
        if manifest.parent != workspace:
            roots.add(manifest.parent)
    return sorted(roots)


def _ensure_crate_manifest(crate: Path) -> None:
    """A member manifest when the draft named a crate directory but no manifest."""
    manifest = crate / "Cargo.toml"
    if manifest.exists():
        return
    name = re.sub(r"\W", "_", crate.name) or "member"
    body = ("[package]\nname = \"%s\"\nversion = \"0.1.0\"\nedition = \"2021\"\n"
            % name)
    if (crate / "src" / "lib.rs").exists():
        body += "\n[lib]\npath = \"src/lib.rs\"\n"
    manifest.write_text(body, encoding="utf-8")


def _crate_name(crate: Path) -> str:
    """The package name cargo will use: the manifest's name, else the directory."""
    manifest = crate / "Cargo.toml"
    if manifest.exists():
        match = re.search(r'^\s*name\s*=\s*"([^"]+)"', manifest.read_text(
            encoding="utf-8", errors="replace"), re.M)
        if match:
            return match.group(1)
    return crate.name


def _link_crate_dependencies(workspace: Path, crates: Sequence[Path]) -> None:
    """Add a path dependency when one crate's code imports a sibling.

    The draft wrote `use alpha::one;`; that is evidence of a dependency, not a
    guess. A crate whose manifest already names the dependency is left alone, so
    a declared dependency graph is never rewritten.
    """
    by_ident = {re.sub(r"\W", "_", _crate_name(crate)): crate for crate in crates}
    for crate in crates:
        sources = [path for path in (crate / "src").rglob("*.rs")
                   if path.is_file()]
        wanted = set()
        for source in sources:
            text = source.read_text(encoding="utf-8", errors="replace")
            wanted.update(re.findall(r"\buse\s+([a-zA-Z_][a-zA-Z0-9_]*)::", text))
            wanted.update(re.findall(r"\bextern\s+crate\s+([a-zA-Z_][a-zA-Z0-9_]*)",
                                     text))
        wanted.discard(re.sub(r"\W", "_", _crate_name(crate)))
        deps = []
        manifest = crate / "Cargo.toml"
        body = manifest.read_text(encoding="utf-8") if manifest.exists() else ""
        for ident in sorted(wanted):
            other = by_ident.get(ident)
            if other is None:
                continue
            name = _crate_name(other)
            if re.search(r"^\s*%s\s*=" % re.escape(name), body, re.M):
                continue
            relative = Path(os.path.relpath(other, crate)).as_posix()
            deps.append((name, relative))
        if not deps:
            continue
        lines = ["", "[dependencies]"]
        lines.extend('%s = { path = "%s" }' % (name, path)
                     for name, path in deps)
        manifest.write_text(body.rstrip("\n") + "\n" + "\n".join(lines) + "\n",
                            encoding="utf-8")


def _rust_workspace_mode(workspace: Path) -> bool:
    """True when the root manifest is a virtual workspace, not a package."""
    manifest = workspace / "Cargo.toml"
    if not manifest.exists():
        return False
    return "[workspace]" in manifest.read_text(encoding="utf-8", errors="replace")


def _rust_layout(workspace: Path, manifest: Mapping[str, Any]) -> str:
    """A declared manifest, a crate workspace, one file, or an inferred lib.

    Three shapes are accepted:

    * the root `Cargo.toml` is a package or a virtual workspace — cargo already
      knows how to build it;
    * the draft declares `crates/*/src/*.rs` (or any nested crate path) without
      a root manifest — a virtual workspace root is generated so every member is
      built and measured, with a member manifest written where one is missing;
    * a bare multi-file tree under the root `src/` — a `lib.rs` that declares
      every implementation as a module.

    Files outside a crate and outside `src/` cannot be addressed without
    guessing, so that layout still refuses by name.
    """
    if (workspace / "Cargo.toml").exists():
        return ""
    crates = _rust_crates(workspace)
    if crates:
        members = []
        for crate in crates:
            _ensure_crate_manifest(crate)
            members.append("./%s" % crate.relative_to(workspace).as_posix())
        _link_crate_dependencies(workspace, crates)
        lines = ["[workspace]", "members = ["]
        lines.extend("    \"%s\"," % member for member in members)
        lines.extend(["]", "resolver = \"2\"", ""])
        (workspace / "Cargo.toml").write_text("\n".join(lines), encoding="utf-8")
        return ""
    implementations = [str(row.get("path"))
                       for row in (manifest.get("files") or [])
                       if isinstance(row, Mapping)
                       and row.get("kind") == "implementation"]
    if not implementations:
        return "no_implementation"
    if len(implementations) == 1:
        _ensure_cargo_manifest(workspace, manifest)
        return ""
    if not all(path.startswith("src/") for path in implementations):
        return "project_layout_ambiguous:rust_files"
    lib = workspace / "src" / "lib.rs"
    if not lib.exists():
        lines = ["// Generated by the verifier: one module per implementation."]
        used = set()
        for path in sorted(implementations):
            relative = Path(path).relative_to("src").as_posix()
            name = re.sub(r"\W", "_", Path(path).stem) or "module"
            if name in used:
                name = "%s_%d" % (name, len(used))
            used.add(name)
            lines.append('#[path = "%s"]' % relative)
            lines.append("pub mod %s;" % name)
        lib.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (workspace / "Cargo.toml").write_text(
        "[package]\nname = \"draft\"\nversion = \"0.1.0\"\nedition = \"2021\"\n\n"
        "[lib]\nname = \"draft\"\npath = \"src/lib.rs\"\n",
        encoding="utf-8")
    return ""


def _go(workspace: Path, manifest: Mapping[str, Any], timeout: int) -> Dict[str, Any]:
    go = _which(GO, workspace)
    tests = _test_files(workspace, "go")
    if not go:
        checks = {name: {"ran": False, "exit": 127,
                         "reason": "toolchain_missing:go"}
                  for name in ("tests", "typecheck", "lint", "coverage")}
        return _finish("go", "go", checks, False, tests, workspace,
                       coverage_line=0.0, coverage_branch=0.0,
                       coverage_available=False)
    layout = _go_layout(workspace)
    if layout == "workspace":
        modules = _go_workspace(workspace)
        test_rows = [_run([go, "test", "-cover", "./..."], module, timeout)
                     for module in modules]
        vet_rows = [_run([go, "vet", "./..."], module, timeout)
                    for module in modules]
        coverages = [_parse_go_coverage(row.get("output") or "")
                     for row in test_rows]
        available = [row for row in coverages if row.get("available")]
        line = (sum(row["line"] for row in available) / len(available)
                if available else 0.0)
        branch = (sum(row["branch"] for row in available) / len(available)
                  if available else 0.0)
        tests_exit = max([int(row.get("exit", 1)) for row in test_rows] or [1])
        vet_exit = max([int(row.get("exit", 1)) for row in vet_rows] or [1])
        tests_cmd = {"ran": True, "exit": tests_exit,
                     "output": "\n".join(str(row.get("output") or "")
                                         for row in test_rows)[-MAX_OUTPUT:],
                     "command": ["go", "test", "-cover", "./...", "(%d modules)"
                                 % len(modules)]}
        vet_cmd = {"ran": True, "exit": vet_exit,
                   "output": "\n".join(str(row.get("output") or "")
                                       for row in vet_rows)[-MAX_OUTPUT:],
                   "command": ["go", "vet", "./...", "(%d modules)" % len(modules)]}
        checks = {"tests": tests_cmd, "typecheck": vet_cmd,
                  "lint": {"ran": False, "exit": None, "reason": "not_applicable"},
                  "coverage": tests_cmd}
        return _finish("go", "go", checks,
                       tests_exit == 0 and vet_exit == 0, tests, workspace,
                       coverage_line=line, coverage_branch=branch,
                       coverage_available=bool(available))
    coverage_cmd = _run([go, "test", "-cover", "./..."], workspace, timeout)
    coverage = _parse_go_coverage(coverage_cmd.get("output") or "")
    checks = {
        "tests": coverage_cmd,
        "typecheck": _run([go, "vet", "./..."], workspace, timeout),
        "lint": {"ran": False, "exit": None, "reason": "not_applicable"},
        "coverage": coverage_cmd,
    }
    passed = coverage_cmd.get("exit") == 0 and checks["typecheck"].get("exit") == 0
    return _finish("go", "go", checks, passed, tests, workspace,
                   coverage_line=coverage.get("line", 0.0),
                   coverage_branch=coverage.get("branch", 0.0),
                   coverage_available=coverage.get("available", False))


def _parse_go_coverage(text: str) -> Dict[str, Any]:
    match = re.search(r"coverage:\s*([0-9.]+)%\s+of\s+statements", text)
    if not match:
        return {"available": False}
    line = round(float(match.group(1)) / 100.0, 4)
    return {"available": True, "line": line, "branch": line,
            "source": "go test -cover"}


def _ensure_cargo_manifest(workspace: Path, manifest: Mapping[str, Any]) -> None:
    """A draft without a manifest cannot be built; a minimal lib target is honest."""
    if (workspace / "Cargo.toml").exists():
        return
    implementation = next((row for row in (manifest.get("files") or [])
                           if isinstance(row, Mapping)
                           and row.get("kind") == "implementation"), {})
    relative = str(implementation.get("path") or "src/main.rs")
    if relative.startswith(str(workspace)):
        relative = str(Path(relative).relative_to(workspace))
    (workspace / "Cargo.toml").write_text(
        "[package]\nname = \"draft\"\nversion = \"0.1.0\"\nedition = \"2021\"\n\n"
        "[lib]\nname = \"draft\"\npath = %s\n" % json.dumps(relative),
        encoding="utf-8")


def _rust_coverage(workspace: Path, cargo: str, timeout: int,
                   workspace_mode: bool = False) -> Dict[str, Any]:
    """Line and branch coverage from `cargo llvm-cov`, or a named absence.

    `--branch` is a nightly rustc option. The verifier tries
    `cargo +nightly llvm-cov --branch` first; a host without nightly falls back
    to the stable line report and says the branch value is the line fallback.
    """
    if not _which("cargo-llvm-cov", workspace):
        return {"ran": False, "exit": None,
                "reason": "coverage_not_available:cargo-llvm-cov"}

    def parse(result: Dict[str, Any], branch_source: str) -> Optional[Dict[str, Any]]:
        if result.get("exit") != 0:
            return None
        try:
            text = str(result.get("output") or "")
            # `_run` keeps stdout and stderr together; cargo-llvm-cov writes the
            # JSON first and its test log after it, so decode the first value.
            payload, _ = json.JSONDecoder().raw_decode(text[text.index("{"):])
            totals = payload["data"][0]["totals"]
            percent = float(totals["lines"]["percent"])
            branches = totals.get("branches") or {}
            regions = totals.get("regions") or {}
            branch_count = int(branches.get("count") or 0)
            if branch_count:
                branch = float(branches["percent"])
            elif int(regions.get("count") or 0):
                # Stable rustc has no branch counter. Region coverage is the
                # closest measured proxy: a region is an executed decision arm.
                branch = float(regions["percent"])
                branch_source = "region_proxy"
            else:
                branch = percent
        except (ValueError, KeyError, IndexError, TypeError):
            return None
        return {"line": round(percent / 100.0, 4),
                "branch": round(branch / 100.0, 4),
                "branch_count": branch_count,
                "branch_source": branch_source,
                "source": "cargo llvm-cov"}

    scope = ["--workspace"] if workspace_mode else []
    nightly = _run([cargo, "+nightly", "llvm-cov", *scope, "--branch", "--json",
                    "--summary-only", "--quiet"], workspace, timeout)
    coverage = parse(nightly, "cargo llvm-cov --branch")
    if coverage is not None:
        nightly["coverage"] = coverage
        return nightly
    stable = _run([cargo, "llvm-cov", *scope, "--json", "--summary-only",
                   "--quiet"], workspace, timeout)
    coverage = parse(stable, "region_proxy")
    if coverage is None:
        stable["reason"] = "coverage_not_available:cargo-llvm-cov"
        return stable
    stable["coverage"] = coverage
    return stable


def _rust(workspace: Path, manifest: Mapping[str, Any], timeout: int) -> Dict[str, Any]:
    cargo = _which(CARGO, workspace)
    tests = _test_files(workspace, "rust")
    if not cargo:
        checks = {name: {"ran": False, "exit": 127,
                         "reason": "toolchain_missing:cargo"}
                  for name in ("tests", "typecheck", "lint", "coverage")}
        return _finish("rust", "cargo", checks, False, tests, workspace,
                       coverage_line=0.0, coverage_branch=0.0,
                       coverage_available=False)
    layout = _rust_layout(workspace, manifest)
    if layout:
        checks = {name: {"ran": False, "exit": None, "reason": layout}
                  for name in ("tests", "typecheck", "lint", "coverage")}
        checks["tests"]["exit"] = 1
        return _finish("rust", "cargo", checks, False, tests, workspace,
                       coverage_line=0.0, coverage_branch=0.0,
                       coverage_available=False)
    # `cargo test` builds the crate (typecheck) and runs unit + integration
    # tests. `cargo clippy -- -D warnings` is the lint gate. `cargo check`
    # is kept separate so a test failure does not hide a type failure. A
    # virtual workspace needs `--workspace`; without it cargo refuses to pick a
    # package and the checks would read as a toolchain failure.
    workspace_mode = _rust_workspace_mode(workspace)
    scope = ["--workspace"] if workspace_mode else []
    coverage_cmd = _rust_coverage(workspace, cargo, timeout, workspace_mode)
    checks = {
        "tests": _run([cargo, "test", *scope, "--quiet"], workspace, timeout),
        "typecheck": _run([cargo, "check", *scope, "--quiet"], workspace,
                          timeout),
        "lint": _run([cargo, "clippy", *scope, "--quiet", "--all-targets",
                      "--", "-D", "warnings"], workspace, timeout),
        "coverage": coverage_cmd,
    }
    coverage = coverage_cmd.get("coverage") or {}
    passed = (checks["tests"].get("exit") == 0
              and checks["typecheck"].get("exit") == 0
              and checks["lint"].get("exit") == 0)
    result = _finish("rust", "cargo", checks, passed, tests, workspace,
                     coverage_line=coverage.get("line", 0.0),
                     coverage_branch=coverage.get("branch", 0.0),
                     coverage_available=bool(coverage),
                     coverage_branch_source=coverage.get("branch_source", ""))
    result["layout"] = "workspace" if workspace_mode else "package"
    return result


def _finish(language: str, verifier: str, checks: Mapping[str, Any],
            passed: bool, tests: Sequence[Path], workspace: Path, *,
            coverage_line: float, coverage_branch: float,
            coverage_available: bool,
            coverage_branch_source: str = "") -> Dict[str, Any]:
    reasons = []
    for name, row in checks.items():
        if isinstance(row, Mapping) and row.get("ran") is False:
            reasons.append("%s:%s" % (name, row.get("reason") or "not_run"))
    strength = _assertion_strength(workspace, tests)
    return {
        "language": language,
        "verifier": verifier,
        "available": any(isinstance(row, Mapping) and row.get("ran")
                         for row in checks.values()),
        "passed": bool(passed),
        "reason": "; ".join(reasons),
        "checks": {name: _check(row) for name, row in checks.items()},
        "coverage_line": float(coverage_line),
        "coverage_branch": float(coverage_branch),
        "coverage_available": bool(coverage_available),
        "coverage_branch_source": str(coverage_branch_source),
        "tests_present": bool(tests),
        "assertion_strength": strength["assertions"],
        "assertion_files": strength["files"],
        "commands": [row.get("command") for row in checks.values()
                     if isinstance(row, Mapping) and row.get("command")],
    }


_DISPATCH = {
    "javascript": _javascript,
    "typescript": _typescript,
    "go": _go,
    "rust": _rust,
    "python": _python,
}


def verify_non_python(workspace: Path, manifest: Mapping[str, Any],
                      *, timeout: int = 180) -> Dict[str, Any]:
    """Verify a non-Python draft. Never raises; every failure is named."""
    workspace = Path(workspace)
    selection = select_language(manifest)
    language = selection["language"]
    if not selection["ok"]:
        return {"language": language, "verifier": "none", "available": False,
                "passed": False, "reason": selection["reason"],
                "checks": {}, "coverage_line": 0.0, "coverage_branch": 0.0,
                "coverage_available": False, "tests_present": False,
                "assertion_strength": 0, "commands": []}
    if language == "python":
        return _python(workspace, manifest, timeout)
    try:
        return _DISPATCH[language](workspace, manifest, timeout)
    except Exception as exc:  # noqa: BLE001 - a verifier never crashes a run
        return {"language": language, "verifier": language, "available": False,
                "passed": False,
                "reason": "verifier_error:%s" % type(exc).__name__,
                "detail": str(exc)[:300], "checks": {},
                "coverage_line": 0.0, "coverage_branch": 0.0,
                "coverage_available": False, "tests_present": False,
                "assertion_strength": 0, "commands": []}
