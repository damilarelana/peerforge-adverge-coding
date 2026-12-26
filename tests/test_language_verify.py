"""PART 384: the verifier follows the draft's language.

A TypeScript/JavaScript/Go/Rust draft is materialized into that language's
layout and measured with that language's toolchain. An unavailable toolchain is
named, never silently passed; an unknown language is refused by name.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from adverge.convergence import gate_pass
from adverge.phases import language_verify
from adverge.phases.language_verify import (select_language,
                                            verify_non_python)
from adverge.phases.materialize import materialize


JS_DRAFT = """## Implementation
### File: src/calc.js
```javascript
export function add(a, b) { return a + b; }
```

### File: tests/calc.test.js
```javascript
import test from 'node:test';
import assert from 'node:assert/strict';
import { add } from '../src/calc.js';

test('adds two numbers', () => {
  assert.equal(add(2, 3), 5);
});
```
"""

TS_DRAFT = """### File: src/calc.ts
```typescript
export function add(a: number, b: number): number { return a + b; }
```

### File: tests/calc.test.ts
```typescript
import test from 'node:test';
import assert from 'node:assert/strict';
import { add } from '../src/calc.ts';

test('adds two numbers', () => {
  assert.equal(add(2, 3), 5);
});
```
"""

GO_DRAFT = """### File: src/greet.go
```go
package main

func Greet() string { return "hi" }
```

### File: tests/greet_test.go
```go
package main

import "testing"

func TestGreet(t *testing.T) {
	if Greet() != "hi" {
		t.Fatal("bad")
	}
}
```
"""

RUST_DRAFT = """### File: Cargo.toml
```toml
[package]
name = "probe"
version = "0.1.0"
edition = "2021"

[lib]
path = "src/lib.rs"
```

### File: src/lib.rs
```rust
pub fn add(a: i32, b: i32) -> i32 { a + b }

pub fn sign(x: i32) -> i32 { if x >= 0 { 1 } else { -1 } }
```

### File: tests/add.rs
```rust
#[test]
fn adds() { assert_eq!(probe::add(2, 3), 5); }

#[test]
fn signs() { assert_eq!(probe::sign(2), 1); assert_eq!(probe::sign(-2), -1); }
```
"""


def test_a_single_non_python_implementation_keeps_its_path(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, JS_DRAFT)
    assert manifest["language"] == "javascript"
    assert manifest["primary"] == "src/calc.js"
    assert (tmp_path / "src" / "calc.js").exists()
    assert not (tmp_path / "src" / "main.py").exists()
    assert manifest["tests"] == ["tests/calc.test.js"]


def test_a_go_test_is_written_beside_its_package(tmp_path: Path) -> None:
    draft = """### File: src/greet.go
```go
package main
func Greet() string { return "hi" }
```

### File: tests/greet_test.go
```go
package main
import "testing"
func TestGreet(t *testing.T) { if Greet() != "hi" { t.Fatal("bad") } }
```
"""
    manifest = materialize(tmp_path, draft)
    assert manifest["tests"] == ["src/greet_test.go"]
    assert (tmp_path / "src" / "greet_test.go").exists()


def test_language_selection_refuses_mixed_and_unknown(tmp_path: Path) -> None:
    mixed = {"files": [{"kind": "implementation", "language": "rust"},
                       {"kind": "implementation", "language": "go"}]}
    assert select_language(mixed)["reason"].startswith("mixed_languages:")
    unknown = {"files": [{"kind": "implementation", "language": "ruby"}]}
    assert select_language(unknown)["reason"] == "unsupported_language:ruby"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_javascript_is_verified_by_node(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, JS_DRAFT)
    result = verify_non_python(tmp_path, manifest)
    assert result["language"] == "javascript"
    assert result["passed"] is True, result
    assert result["checks"]["tests"]["exit"] == 0
    assert result["commands"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_typescript_runs_tests_with_type_stripping(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, TS_DRAFT)
    result = verify_non_python(tmp_path, manifest)
    assert result["language"] == "typescript"
    assert result["checks"]["tests"]["exit"] == 0, result
    # tsc may or may not exist; if it does not, the reason is named and the
    # test run is still the check that decided the verdict.
    if result["checks"]["typecheck"]["ran"] is False:
        assert "toolchain_missing:tsc" in result["checks"]["typecheck"]["reason"]
        assert result["passed"] is True
    else:
        assert result["checks"]["typecheck"]["exit"] == 0, result["checks"]


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_go_is_verified_by_go_test_and_parses_coverage(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, GO_DRAFT)
    result = verify_non_python(tmp_path, manifest, timeout=240)
    assert result["language"] == "go"
    assert result["checks"]["tests"]["ran"] is True
    assert result["checks"]["tests"]["exit"] == 0, result["checks"]["tests"]
    assert result["checks"]["typecheck"]["exit"] == 0
    assert result["passed"] is True
    assert (tmp_path / "go.mod").exists()
    assert result["coverage_available"] is True
    assert 0.0 < result["coverage_line"] <= 1.0


@pytest.mark.skipif(shutil.which("cargo") is None, reason="cargo is not installed")
def test_rust_is_verified_by_cargo(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, RUST_DRAFT)
    result = verify_non_python(tmp_path, manifest, timeout=240)
    assert result["language"] == "rust"
    assert result["checks"]["tests"]["ran"] is True
    assert result["checks"]["tests"]["exit"] == 0, result["checks"]
    assert result["checks"]["typecheck"]["exit"] == 0
    assert result["checks"]["lint"]["exit"] == 0, result["checks"]["lint"]
    assert result["passed"] is True
    if result["checks"]["coverage"]["ran"]:
        assert result["coverage_available"] is True
        assert 0.0 < result["coverage_line"] <= 1.0
        assert result["coverage_branch_source"] in (
            "cargo llvm-cov --branch", "region_proxy")
        assert 0.0 < result["coverage_branch"] <= 1.0
    else:
        assert "cargo-llvm-cov" in result["checks"]["coverage"]["reason"]


def test_a_missing_toolchain_is_named(monkeypatch, tmp_path: Path) -> None:
    manifest = materialize(tmp_path, JS_DRAFT)
    monkeypatch.setattr(language_verify, "_which", lambda name, workspace: None)
    result = verify_non_python(tmp_path, manifest)
    assert result["passed"] is False
    assert result["checks"]["tests"]["ran"] is False
    assert "toolchain_missing:node" in result["checks"]["tests"]["reason"]


def test_an_unknown_language_is_refused_by_name(tmp_path: Path) -> None:
    manifest = {"files": [{"kind": "implementation", "language": "ruby"}]}
    result = verify_non_python(tmp_path, manifest)
    assert result["passed"] is False
    assert result["reason"] == "unsupported_language:ruby"


def test_the_gate_uses_the_language_verdict() -> None:
    config = {"quality": {"line_min": 0.8, "branch_min": 0.7}}
    passing = {"language": "rust", "verification_passed": True,
               "proof_all_passed": True}
    failing = {"language": "rust", "verification_passed": False,
               "proof_all_passed": False}
    assert gate_pass(passing, config) is True
    assert gate_pass(failing, config) is False
    assert gate_pass({"language": "rust"}, config) is False, "missing fails closed"


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_two_go_modules_are_inferred_into_a_workspace(tmp_path: Path) -> None:
    draft = """### File: alpha/go.mod
```
module alpha

go 1.22
```
### File: alpha/a.go
```go
package alpha
func A() int { return 1 }
```
### File: alpha/a_test.go
```go
package alpha
import "testing"
func TestA(t *testing.T) { if A() != 1 { t.Fatal("bad") } }
```
### File: beta/go.mod
```
module beta

go 1.22
```
### File: beta/b.go
```go
package beta
func B() int { return 2 }
```
### File: beta/b_test.go
```go
package beta
import "testing"
func TestB(t *testing.T) { if B() != 2 { t.Fatal("bad") } }
```
"""
    manifest = materialize(tmp_path, draft)
    result = verify_non_python(tmp_path, manifest, timeout=240)
    assert result["passed"] is True, result
    assert (tmp_path / "go.work").exists()
    assert result["coverage_available"] is True
    assert result["coverage_line"] == 1.0


@pytest.mark.skipif(shutil.which("cargo") is None, reason="cargo is not installed")
def test_two_rust_files_are_inferred_into_one_lib(tmp_path: Path) -> None:
    draft = """### File: src/one.rs
```rust
pub fn one() -> i32 { 1 }
```
### File: src/two.rs
```rust
pub fn two() -> i32 { 2 }
```
### File: tests/both.rs
```rust
#[test]
fn both() { assert_eq!(draft::one::one(), 1); assert_eq!(draft::two::two(), 2); }
```
"""
    manifest = materialize(tmp_path, draft)
    result = verify_non_python(tmp_path, manifest, timeout=300)
    assert result["passed"] is True, result
    assert (tmp_path / "Cargo.toml").exists()
    assert "pub mod one;" in (tmp_path / "src/lib.rs").read_text()


@pytest.mark.skipif(shutil.which("cargo") is None, reason="cargo is not installed")
def test_nested_crates_become_a_virtual_workspace(tmp_path: Path) -> None:
    """Two declared crates without a root manifest get a workspace root.

    The draft's paths are project relative (`crates/alpha/src/lib.rs`). The
    materializer used to re-root them under `src/`, which broke the crate path;
    it now keeps a declared crate layout, and the verifier writes the member
    manifests and the virtual workspace root that cargo needs.
    """
    draft = """### File: crates/alpha/src/lib.rs
```rust
pub fn one() -> i32 { 1 }

#[cfg(test)]
mod tests {
    #[test]
    fn one_is_one() { assert_eq!(super::one(), 1); }
}
```
### File: crates/beta/src/lib.rs
```rust
pub fn two() -> i32 { 2 }
```
### File: crates/beta/tests/beta.rs
```rust
#[test]
fn two_is_two() { assert_eq!(beta::two(), 2); }
```
"""
    manifest = materialize(tmp_path, draft)
    assert (tmp_path / "crates/alpha/src/lib.rs").is_file()
    assert not (tmp_path / "src/crates").exists()
    result = verify_non_python(tmp_path, manifest, timeout=300)
    assert result["passed"] is True, result
    assert result["layout"] == "workspace"
    root = (tmp_path / "Cargo.toml").read_text()
    assert "[workspace]" in root
    assert "./crates/alpha" in root and "./crates/beta" in root
    assert (tmp_path / "crates/alpha/Cargo.toml").is_file()
    assert (tmp_path / "crates/beta/Cargo.toml").is_file()


@pytest.mark.skipif(shutil.which("cargo") is None, reason="cargo is not installed")
def test_a_crate_that_imports_a_sibling_gets_a_path_dependency(tmp_path: Path) -> None:
    draft = """### File: crates/alpha/src/lib.rs
```rust
pub fn one() -> i32 { 1 }
```
### File: crates/beta/src/lib.rs
```rust
use alpha::one;

pub fn two() -> i32 { one() + 1 }

#[cfg(test)]
mod tests {
    #[test]
    fn two_is_two() { assert_eq!(super::two(), 2); }
}
```
"""
    manifest = materialize(tmp_path, draft)
    result = verify_non_python(tmp_path, manifest, timeout=300)
    assert result["passed"] is True, result
    beta = (tmp_path / "crates/beta/Cargo.toml").read_text()
    assert "[dependencies]" in beta
    assert 'alpha = { path = "../alpha" }' in beta
