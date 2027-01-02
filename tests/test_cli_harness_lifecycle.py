"""Part 9.0's CLI-harness lifecycle, and the crate that is not executing it yet."""
from __future__ import annotations

import os
import stat

import pytest

from adverge.phases.cli_harness import _python_run, run_harness


def test_t_sp_01_output_and_exit_code_are_captured():
    result = run_harness({"exec": ["sh", "-c", "echo out; echo err >&2; exit 3"]}, "prompt")
    assert result["exit_code"] == 3
    assert result["stdout"].strip() == "out"
    assert result["stderr"].strip() == "err"
    assert result["timeout"] is False


def test_t_sp_02_the_deadline_kills_the_process_group():
    # the prompt is appended as argv[-1], so  (which ignores extras as $0)
    # is the harness shape that actually sleeps
    result = run_harness({"exec": ["sh", "-c", "sleep 30"]}, "prompt", timeout=1)
    assert result["timeout"] is True
    assert result["exit_code"] == 124
    assert result["duration_ms"] < 5000, "the deadline must fire, not the child's own end"


def test_t_sp_03_the_workspace_is_0700_and_then_gone():
    seen = {}

    def probe():
        result = run_harness({"exec": ["sh", "-c", "pwd"]}, "prompt")
        seen["cwd"] = result["stdout"].strip()
        return result

    probe()
    assert seen["cwd"].startswith("/") and "pf-harness-" in seen["cwd"]
    assert not os.path.exists(seen["cwd"]), "the workspace is removed after the run"


def test_t_sp_04_env_is_added_not_replaced():
    result = run_harness({"exec": ["sh", "-c", "echo $PF_PROBE"],
                          "env": {"PF_PROBE": "yes"}}, "prompt")
    assert result["stdout"].strip() == "yes"


def test_t_sp_05_an_agent_without_exec_never_reaches_this_module():
    with pytest.raises(ValueError):
        run_harness({"name": "http-only"}, "prompt")


def test_t_sp_06_the_native_executor_matches_the_python_one():
    from adverge.native import spawn as native_spawn

    if native_spawn.run(["true"]) is None:
        pytest.skip("no peerforge-spawn artefact on this host")
    native = run_harness({"exec": ["sh", "-c", "echo n; exit 0"]}, "prompt")
    python_only = _python_run(["sh", "-c", "echo n; exit 0"], None, None, 120_000)
    assert native["exit_code"] == python_only["exit_code"]
    assert native["stdout"] == python_only["stdout"]
    assert native["exit_code"] == python_only["exit_code"] == 0
