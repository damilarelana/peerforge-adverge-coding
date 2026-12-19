"""The draft -> files join (VER-5 materialization).

A live run on 2026-11-22 returned the implementation and the tests as two
```python fences named `# add.py` and `# test_add.py`. The old verifier treated
both as implementation, wrote no test file, and failed a correct answer. These
tests pin the parser, the file layout, the import rewrite, and the two stale-
workspace behaviours that made the failure look like a model fault.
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
from pathlib import Path

import pytest

from adverge.phases.materialize import (MaterializeError, materialize,
                                        parse_draft)
from adverge.phases.verify import verify_draft


LIVE_ANSWER = """Here is the implementation:

```python
# add.py
def add(a: int, b: int) -> int:
    \"\"\"Return the sum of two integers.\"\"\"
    return a + b
```

```python
# test_add.py
import pytest

from add import add


def test_add():
    assert add(1, 2) == 3
```
"""

CONTRACT_ANSWER = """## Implementation
```python
def add(a: int, b: int) -> int:
    return a + b
```

## Tests
```python-tests
from src.main import add

def test_add() -> None:
    assert add(2, 3) == 5
```
"""

MULTI_FILE = """### File: src/store.py
```python
class Store:
    def __init__(self) -> None:
        self.items: list[int] = []

    def add(self, value: int) -> None:
        self.items.append(value)
```

### File: src/formatting.py
```python
def label(count: int) -> str:
    return "item" if count == 1 else "items"
```

### File: tests/test_store.py
```python-tests
from store import Store
from formatting import label

def test_add() -> None:
    s = Store()
    s.add(1)
    assert s.items == [1]
    assert label(1) == "item"
```
"""


def test_live_answer_is_two_files_not_one(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, LIVE_ANSWER)
    assert manifest["tests_missing"] is False
    assert manifest["tests"] == ["tests/test_add.py"]
    assert manifest["implementations"] == ["src/main.py"]
    assert (tmp_path / "src" / "main.py").exists()
    assert not (tmp_path / "src" / "add.py").exists()
    main_row = next(row for row in manifest["files"] if row["path"] == "src/main.py")
    assert main_row["declared_path"] == "src/add.py"
    test_text = (tmp_path / "tests" / "test_add.py").read_text()
    assert "from src.main import add" in test_text
    assert "import pytest" not in test_text, "the unused import fails ruff F401"


def test_a_bare_import_with_a_noqa_comment_is_rewritten(tmp_path: Path) -> None:
    """The model's `import hello  # noqa: F401` must still be retargeted.

    The bare-import pattern used to require end-of-line immediately after the
    module, so a trailing comment left a root `hello.py` draft unrewritten
    while it was materialised as `src/main.py`; every test then failed with
    ModuleNotFoundError.
    """
    draft = """### File: hello.py
```python
print("hello")
```

### File: tests/test_hello.py
```python-tests
import hello  # noqa: F401

def test_hello(capsys):
    assert capsys.readouterr().out == "hello\\n"
```
"""
    materialize(tmp_path, draft)
    text = (tmp_path / "tests" / "test_hello.py").read_text()
    assert "import src.main" in text
    assert "import hello" not in text


def test_a_dynamic_import_is_rewritten(tmp_path: Path) -> None:
    """`importlib.import_module("hello")` must follow the same alias."""
    draft = """### File: hello.py
```python
print("hello")
```

### File: tests/test_hello.py
```python-tests
import importlib

def test_hello(capsys):
    importlib.import_module("hello")
    assert capsys.readouterr().out == "hello\\n"
```
"""
    materialize(tmp_path, draft)
    text = (tmp_path / "tests" / "test_hello.py").read_text()
    assert 'importlib.import_module("src.main")' in text
    assert 'importlib.import_module("hello")' not in text


def test_the_declared_root_path_remains_loadable(tmp_path: Path) -> None:
    """A path-based test must find the declared `hello.py`, not only src.main."""
    draft = """### File: hello.py
```python
print("hello")
```

### File: tests/test_hello.py
```python-tests
import importlib.util
from pathlib import Path

def test_hello(capsys):
    path = _repo_root() / "hello.py"
    spec = importlib.util.spec_from_file_location("hello", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert capsys.readouterr().out == "hello\\n"
```
"""
    materialize(tmp_path, draft)
    assert (tmp_path / "hello.py").exists()
    assert (tmp_path / "src" / "main.py").read_text() == 'print("hello")\n'


def test_the_contract_format_is_unchanged(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, CONTRACT_ANSWER)
    assert manifest["tests"] == ["tests/test_main.py"]
    assert "def add" in (tmp_path / "src" / "main.py").read_text()


def test_a_multi_file_draft_keeps_every_file_and_gets_a_shim(tmp_path: Path) -> None:
    manifest = materialize(tmp_path, MULTI_FILE)
    assert (tmp_path / "src" / "store.py").exists()
    assert (tmp_path / "src" / "main.py").exists()
    shim = (tmp_path / "src" / "main.py").read_text()
    assert "from .store import Store" in shim
    assert "__all__" in shim
    test_text = (tmp_path / "tests" / "test_store.py").read_text()
    assert "from src.store import Store" in test_text
    assert "from src.formatting import label" in test_text
    assert manifest["tests"] == ["tests/test_store.py"]


def test_a_test_only_draft_is_refused_by_name(tmp_path: Path) -> None:
    with pytest.raises(MaterializeError) as caught:
        materialize(tmp_path, "```python-tests\ndef test_x():\n    assert True\n```")
    assert caught.value.code == "no_implementation"


def test_parent_traversal_is_refused(tmp_path: Path) -> None:
    with pytest.raises(MaterializeError) as caught:
        materialize(tmp_path, "### File: ../escape.py\n```python\nx = 1\n```")
    assert caught.value.code == "unsafe_path"


def test_classification_prefers_the_code_over_the_fence_label() -> None:
    files = parse_draft(LIVE_ANSWER)
    kinds = {item.path: item.kind for item in files}
    assert kinds == {"src/add.py": "implementation", "tests/test_add.py": "test"}


def test_verify_materializes_and_passes_the_live_shape(tmp_path: Path) -> None:
    from adverge.config_loader import load_global_config

    result = verify_draft("t-materialize", 0, 1, "opencode",
                          {"text": LIVE_ANSWER}, load_global_config(),
                          tmp_path, base=tmp_path)
    assert result["canonical"] is True
    assert result["tests_present"] is True
    assert result["pytest"] == 0, result.get("pytest_output")
    assert result["mypy_exit"] == 0
    assert result["ruff_exit"] == 0
    assert result["coverage_line"] >= 0.99
    assert result["materialization"]["tests"] == ["tests/test_add.py"]


def test_verify_removes_files_the_previous_draft_wrote(tmp_path: Path) -> None:
    from adverge.config_loader import load_global_config

    ws = tmp_path / "t-stale" / "work" / "s0" / "r1" / "opencode"
    (ws / "src").mkdir(parents=True)
    (ws / "src" / "stale.py").write_text("x = 1\n", encoding="utf-8")
    (ws / "tests").mkdir()
    (ws / "tests" / "test_stale.py").write_text(
        "def test_stale():\n    assert True\n", encoding="utf-8")
    result = verify_draft("t-stale", 0, 1, "opencode",
                          {"text": LIVE_ANSWER}, load_global_config(),
                          tmp_path, base=tmp_path)
    assert not (ws / "src" / "stale.py").exists()
    assert not (ws / "tests" / "test_stale.py").exists()
    assert result["coverage_line"] >= 0.99


def test_the_manifest_is_json_on_disk(tmp_path: Path) -> None:
    materialize(tmp_path, LIVE_ANSWER)
    saved = json.loads((tmp_path / "materialization.json").read_text())
    assert saved["primary"] == "src/main.py"
    assert saved["ok"] is True
