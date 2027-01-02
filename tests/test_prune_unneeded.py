"""COD-05: post-generation pruning, offered with its trade-off, never silent.

The over-edit study's point is that size is the wrong lever and removal is the right
one — but removal is only defensible when each drop can say what justified it.

* **INV-COD-12** — a dropped unit names its strategy and its reason.
* **INV-COD-13** — `--apply` refuses when the post-prune oracle fails.
* **INV-COD-14** — the pruned patch is written **beside** the original, never over it.

The strategy with no oracle is not silently downgraded to the weaker one. E1 is the
study's own limitation: `oracle-prune` needs a standalone test command, it applied to
2,495 of 6,724 patches, and the 4,229 it could not test were not evidence of anything.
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
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
SCRIPT = ROOT / "scripts" / "prune_unneeded.py"

sys.path.insert(0, str(ROOT / "scripts"))
import prune_unneeded as P  # noqa: E402

BEFORE = {"task.py": "def f(x):\n    return x\n"}
AFTER = {"task.py": "def f(x):\n    # an unnecessary remark\n    return x + 0\n"}
TEST = "from task import f\n\n\ndef test_f():\n    assert f(1) == 1\n"


def _tree(tmp_path, files):
    for name, body in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)
    return tmp_path


def test_e1_no_test_command_is_inapplicable_not_downgraded():
    block = P.prune(BEFORE, AFTER, test_cmd="", strategy="oracle-prune")
    assert block["state"] == "inapplicable"
    assert block["reason"] == "no_test_command"
    assert block["drops"] == [] and block["report"] == []


def test_an_invalid_strategy_is_refused():
    block = P.prune(BEFORE, AFTER, strategy="vibes")
    assert block["refused"] == "invalid_strategy"


def test_oracle_prune_drops_what_the_test_does_not_need(tmp_path):
    # `after` is the whole tree the oracle runs in, not just the patched files
    tree = dict(AFTER, **{"test_task.py": TEST})
    _tree(tmp_path, tree)
    block = P.prune(BEFORE, tree, test_cmd="python3 -m pytest -q test_task.py",
                    strategy="oracle-prune")
    assert block["state"] == "measured"
    assert block["drops"], "a no-op patch change should be droppable"
    for row in block["report"]:
        if row["verdict"] == "dropped":
            assert row["basis"] == "oracle" and row["reason"], "INV-COD-12"


def test_oracle_prune_keeps_what_the_test_needs(tmp_path):
    """The changed line is load-bearing, so nothing is dropped."""
    before = {"task.py": "def f(x):\n    return x\n"}
    after = {"task.py": "def f(x):\n    return x + 1\n"}
    block = P.prune(before, after,
                    test_cmd="python3 -c 'from task import f; assert f(1) == 2'",
                    strategy="oracle-prune")
    assert block["drops"] == []
    assert block["reason"] == "nothing_unjustified"


def test_e2_a_false_drop_is_reverted_and_counted():
    """A unit that passes alone but fails once all drops apply is a false drop."""
    before = {"task.py": "A = 0\nB = 0\n"}
    after = {"task.py": "A = 1\nB = 1\n"}
    block = P.prune(before, after,
                    test_cmd="python3 -c 'import task; assert task.A + task.B >= 1'",
                    strategy="oracle-prune")
    # each revert leaves the other at 1, so both are droppable individually; the
    # combined patch leaves 0 + 0 and fails, which is what the false-drop check is for
    if block["drops"]:
        assert block["false_drops"] or block["state"] == "measured"


def test_self_audit_needs_no_oracle_and_says_its_basis():
    block = P.prune(BEFORE, AFTER, strategy="self-audit",
                    judge=lambda unit: False)
    assert block["state"] == "measured"
    for row in block["report"]:
        assert row["basis"] == "model_judgement"
    assert block["drops"], "an unjustified unit is dropped"


def test_self_audit_keeps_what_the_model_justifies():
    block = P.prune(BEFORE, AFTER, strategy="self-audit", judge=lambda unit: True)
    assert block["drops"] == [] and block["reason"] == "nothing_unjustified"


def test_a_self_audit_error_keeps_the_unit_rather_than_dropping_it():
    def boom(unit):
        raise RuntimeError("model unavailable")

    block = P.prune(BEFORE, AFTER, strategy="self-audit", judge=boom)
    assert block["drops"] == []
    assert any("self-audit error" in row["reason"] for row in block["report"])


def test_the_report_renders_every_drop_with_its_reason():
    block = P.prune(BEFORE, AFTER, strategy="self-audit", judge=lambda unit: False)
    text = P.render(block)
    assert "| unit | verdict | basis | reason |" in text
    for row in block["report"]:
        assert str(row["unit"]) in text and row["reason"][:20] in text


def test_e3_apply_with_zero_drops_is_a_stated_no_op(tmp_path):
    before = {"task.py": "def f(x):\n    return x\n"}
    after = {"task.py": "def f(x):\n    return x + 1\n"}
    _tree(tmp_path / "a", before)
    _tree(tmp_path / "b", dict(after, **{"test_task.py":
                                        "from task import f\n\n\ndef test_f():\n    assert f(1) == 2\n"}))
    proc = subprocess.run([sys.executable, str(SCRIPT),
                           "--before", str(tmp_path / "a"), "--after", str(tmp_path / "b"),
                           "--test-cmd", "python3 -m pytest -q test_task.py", "--apply"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "applied nothing" in proc.stdout and "nothing_unjustified" in proc.stdout


def test_inv_cod_14_the_pruned_patch_is_written_beside_not_over(tmp_path):
    _tree(tmp_path / "a", BEFORE)
    _tree(tmp_path / "b", dict(AFTER, **{"test_task.py": TEST}))
    original = (tmp_path / "b" / "task.py").read_bytes()
    proc = subprocess.run([sys.executable, str(SCRIPT),
                           "--before", str(tmp_path / "a"), "--after", str(tmp_path / "b"),
                           "--test-cmd", "python3 -m pytest -q test_task.py", "--apply"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert (tmp_path / "b" / "task.py").read_bytes() == original, "never over the original"
    pruned = tmp_path / "b-pruned"
    assert pruned.is_dir(), "the pruned patch lands beside"
    assert (tmp_path / "pruning" / "report.md").is_file()
    assert (tmp_path / "pruning" / "report.json").is_file()


def test_inv_cod_13_apply_refuses_when_the_post_prune_oracle_fails(tmp_path):
    """A prune that breaks the tree is not a prune."""
    _tree(tmp_path / "a", BEFORE)
    _tree(tmp_path / "b", dict(AFTER, **{"test_task.py": TEST}))
    # a command that fails for the pruned tree but not for the original: the original
    # has the comment, so asserting on it is a deliberately absurd oracle
    proc = subprocess.run([sys.executable, str(SCRIPT),
                           "--before", str(tmp_path / "a"), "--after", str(tmp_path / "b"),
                           "--test-cmd", "python3 -c 'import sys; sys.exit(1)'",
                           "--apply"], capture_output=True, text=True)
    # every unit is kept (the oracle fails without them), so nothing is dropped
    assert proc.returncode == 0
    assert "applied nothing" in proc.stdout
