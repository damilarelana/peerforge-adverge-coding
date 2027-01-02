#!/usr/bin/env python3
"""PART 479: the health predicate must ask the question dispatch answers.

`swarm_sequential` refused healthy harnesses. The refusal was not the chain
being wrong about a broken tool: it was the chain asking a different question
than the spawn asks.

A roster row can declare its program as a shell wrapper:

    command: "zsh -c 'source ~/.zshrc; pi'"
    health_check: "command -v pi"

Dispatch runs the wrapper, which sources `.zshrc`, which is what puts `pi` on
PATH. The health check runs `command -v pi` in the *ambient* shell, which does
not have that PATH. Measured on this host with `PATH=/usr/bin:/bin` — the
environment a systemd unit, a cron job or the packaged service gives the
runner — the contrast is:

    pi       health(bare)=127   health(wrapped)=0   dispatch=0
    omp      health(bare)=127   health(wrapped)=0   dispatch=0
    hermes   health(bare)=127   health(wrapped)=0   dispatch=0

So the majority of the six-harness pool was refused with `E_SEQ_UNHEALTHY`
while every one of them would have run. It worked in an interactive shell only
because that shell's PATH already carried the directories the wrapper adds.

Two things are pinned here:

* the roster invariant — a wrapper row's `health_check` runs in the same
  wrapper, so the probe cannot disagree with the spawn it guards;
* the diagnostic — when a probe fails while dispatch resolves, the reason is
  `health_check_disagrees_with_dispatch`, not `health_check_failed`, and the
  refusal message names it.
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



import os
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = _repo_root()
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adverge.runner import chain as chain_mod  # noqa: E402

ROSTER = REPO_ROOT / "adverge" / "agents.yaml"
WRAPPERS = ("zsh", "bash", "sh")


def _rows() -> list[dict]:
    data = yaml.safe_load(ROSTER.read_text(encoding="utf-8")) or {}
    return [row for row in (data.get("agents") or []) if isinstance(row, dict)]


def _wrapper_shell(command: str) -> str:
    """The shell a `command` is wrapped in, or "" when it is a direct program."""
    tokens = str(command or "").split()
    if len(tokens) >= 2 and tokens[0] in WRAPPERS and tokens[1] in ("-c", "-lc"):
        return tokens[0]
    return ""


# ── the roster invariant ─────────────────────────────────────────────────
@pytest.mark.parametrize("row", _rows(), ids=lambda r: str(r.get("id")))
def test_a_wrapped_command_is_probed_in_that_same_wrapper(row):
    shell = _wrapper_shell(row.get("command"))
    if not shell:
        pytest.skip("direct program row: a bare probe asks the right question")
    check = str(row.get("health_check") or "")
    assert check.strip(), "a wrapper row with no health_check cannot be guarded"
    assert _wrapper_shell(check) == shell, (
        "%s declares `command: %s` but probes with %r; the probe runs in the "
        "ambient shell while dispatch runs the wrapper, so it answers 127 for a "
        "harness that spawns" % (row.get("id"), row.get("command"), check))


def test_every_row_declares_a_health_check():
    for row in _rows():
        assert str(row.get("health_check") or "").strip(), (
            "%s has no health_check; an unguarded member is refused or spawned "
            "by accident" % row.get("id"))


# ── the diagnostic ───────────────────────────────────────────────────────
def test_a_probe_that_fails_while_dispatch_resolves_is_named_as_a_disagreement(monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    row = {"id": "wrapped", "harness": "wrapped",
           "command": "zsh -c 'source ~/.zshrc; printf x'",
           "health_check": "false"}
    health = chain_mod.health_for(row)
    assert health["healthy"] is False, "a failing probe is never overridden"
    assert health["dispatch_resolvable"] is True
    assert health["reason"] == "health_check_disagrees_with_dispatch"


def test_a_probe_that_fails_and_nothing_resolves_is_a_plain_failure(monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    row = {"id": "absent", "harness": "absent",
           "command": "/nonexistent/definitely-not-a-program",
           "health_check": "false"}
    health = chain_mod.health_for(row)
    assert health["healthy"] is False
    assert health["dispatch_resolvable"] is False
    assert health["reason"] == "health_check_failed"


def test_a_wrapper_probe_that_succeeds_is_healthy_under_a_minimal_path(monkeypatch, tmp_path):
    """The shipped shape, end to end: the probe reaches what dispatch reaches."""
    marker = tmp_path / "tool"
    marker.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    marker.chmod(0o755)
    rc = tmp_path / "rc"
    rc.write_text("export PATH=%s:$PATH\n" % tmp_path, encoding="utf-8")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    row = {"id": "wrapped", "harness": "wrapped",
           "command": "sh -c '. %s; tool'" % rc,
           "health_check": "sh -c '. %s; command -v tool'" % rc}
    health = chain_mod.health_for(row)
    assert health["healthy"] is True, health
    assert health["dispatch_resolvable"] is True
    assert health["reason"] == ""


def test_the_refusal_message_names_the_disagreement(tmp_path):
    """The operator reads why, not just that it refused."""
    from part379_helpers import make_repo

    repo = make_repo(tmp_path, harnesses=("wrapped", "other"), verify="none")
    # Replace the helper's healthy rows with the shape under test: a wrapper
    # command whose probe cannot see what the wrapper's `source` provides.
    repo.config["agents"] = [
        {"id": "wrapped-agent", "harness": "wrapped", "api_backend": "",
         "api_base": "", "command": "/bin/sh -c 'exit 0'",
         "health_check": "false"},
        {"id": "other-agent", "harness": "other", "api_backend": "",
         "api_base": "", "command": "/bin/sh -c 'exit 0'",
         "health_check": "/bin/sh -c 'exit 0'"},
    ]
    result = repo.run(sequence=["wrapped", "other"])
    assert result["status"] == "failed", result
    assert result["code"] == "E_SEQ_UNHEALTHY"
    assert "health_check_disagrees_with_dispatch" in result["error"]["message"]
    assert result["spawned_harnesses"] == 0
