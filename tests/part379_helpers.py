"""Shared fixtures for the PART 379 `swarm_sequential` tests.

Every test builds a real git repository in `tmp_path` and points fake CLI
harnesses at executable shell scripts. No test calls a model or the network: the
"agent" is a script that edits files, prints, sleeps or exits non-zero — exactly
the fake-harness pattern the plan's T-SEQ list requires. A command-mode repo
(`make_repo(..., spawn="command")`, `make_script(..., {"stdin": True})`) runs the
same script through `/bin/sh -lc` with the prompt on stdin, the shipped schema's
shape. A configured shell verifier (`modes.swarm_sequential.verify_command`)
supplies the pass/fail signal.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path

from adverge.runner import chain as chain_mod
from adverge.runner import handoff

TASK_TEXT = "Improve the artifact described by the task, preserving what already works."


def git_env() -> dict:
    env = dict(os.environ)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    env["GIT_AUTHOR_NAME"] = env["GIT_COMMITTER_NAME"] = "test"
    env["GIT_AUTHOR_EMAIL"] = env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    return env


def shell(cmd: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          check=check, env=git_env())


def git(repo: Path, *args: str, check: bool = True) -> str:
    result = shell(["git", *args], repo, check=check)
    return result.stdout.strip()


def _q(value: str) -> str:
    """A single-quoted shell literal, safe inside the generated scripts."""
    return shlex.quote(str(value))


def make_script(path: Path, name: str, scenario: dict, script_dir: Path) -> Path:
    """Write one executable fake harness script for `name`.

    A fake `exec` harness receives the prompt as its last argument, so it logs
    that argument. A fake `command` harness (the shipped/documented shape) gets
    the prompt on **stdin**, so with ``scenario["stdin"]`` it drains stdin into
    the same prompt log first. Both then behave identically: append/create
    files, write `message.txt`, sleep, exit non-zero.
    """
    lines = ["#!/bin/sh", "set -u"]
    prompt_log = script_dir / ("%s.prompt" % name)
    if scenario.get("stdin"):
        lines += ['cat > "%s"' % prompt_log]
        if scenario.get("stdin_append"):
            # Append the prompt to a file in the worktree (cwd), so a chain
            # test can prove the stdin content reached the committed step.
            lines.append('cat "%s" >> %s' % (prompt_log,
                                             _q(scenario["stdin_append"])))
    else:
        lines += [
            'last=""',
            'for a in "$@"; do last="$a"; done',
            'printf "%%s" "$last" > "%s"' % prompt_log,
        ]
    lines.append('printf "start %s\\n" >> "%s"' % (name, script_dir / "spawn.log"))
    message = scenario.get("message")
    if message:
        lines.append(
            'if [ -n "${PEERFORGE_MESSAGE_PATH:-}" ]; then '
            'printf "%s\\n" > "$PEERFORGE_MESSAGE_PATH"; fi' % str(message))
    if scenario.get("print_secret"):
        lines.append("printf '%s\\n' 'sk-abcdefghijklmnopqrstuvwx'")
    for text in scenario.get("append") or []:
        lines.append("printf '%%s\\n' %s >> work.txt" % _q(text))
    for item in scenario.get("create") or []:
        dest = item.get("path", "new-file.txt") if isinstance(item, dict) else item
        text = item.get("text", "new") if isinstance(item, dict) else "new"
        lines.append("mkdir -p \"$(dirname %s)\" 2>/dev/null || true" % _q(dest))
        lines.append("printf '%%s\\n' %s > %s" % (_q(text), _q(dest)))
    if scenario.get("artifact"):
        lines.append('mkdir -p tasks/task-1 2>/dev/null || true')
        lines.append('printf "artifact\\n" > tasks/task-1/run-artifact.txt')
    if scenario.get("noop"):
        lines.append(":")
    if scenario.get("sleep"):
        lines.append("sleep %s" % scenario["sleep"])
    if scenario.get("edit_git_config"):
        lines.append('printf "[user]\\n" >> "%s/.git/config"'
                     % scenario["edit_git_config"])
    if scenario.get("edit_git_hook"):
        lines.append('mkdir -p "%s/.git/hooks" 2>/dev/null || true'
                     % scenario["edit_git_hook"])
        lines.append('printf "#!/bin/sh\\nexit 0\\n" > "%s/.git/hooks/pre-commit"'
                     % scenario["edit_git_hook"])
    if scenario.get("edit_contract"):
        lines.append('printf "tampered\\n" >> %s'
                     % _q("adverge/contracts/sequential_handoff.md"))
    if scenario.get("leave_env"):
        lines.append('printf "SECRET=1\\n" > .env')
    if scenario.get("deny_stage"):
        lines += ['printf "SECRET=1\\n" > .env',
                  'git add -f .env',
                  'printf "source change\\n" >> work.txt',
                  'rm -f .env']
    if scenario.get("bigfile"):
        lines.append('printf "x" > big.bin; i=0; while [ $i -lt 200 ]; do '
                     'printf "xxxxxxxxxxxxxxxx" >> big.bin; i=$((i+1)); done')
    if scenario.get("symlink_escape"):
        lines.append('ln -sf /etc/passwd escape-link')
        lines.append('git add -f escape-link 2>/dev/null || true')
    if scenario.get("write_operator"):
        lines.append('printf "operator write\\n" > "%s/operator-extra.txt"'
                     % scenario["write_operator"])
    if scenario.get("commit_operator"):
        lines.append('git -C "%s" -c user.name=op -c user.email=op@invalid '
                     'commit --allow-empty -qm "operator commit"'
                     % scenario["commit_operator"])
    if scenario.get("commit"):
        lines += ['git -c user.name=fake -c user.email=fake@invalid add -A',
                  'git -c user.name=fake -c user.email=fake@invalid '
                  'commit -qm "agent commit"']
    if scenario.get("expectations_edit"):
        payload = ('{"acceptance": ["suite"], "non_regression": ["suite"], '
                   '"changed": true}')
        lines.append('printf %%s\\n %s > %s'
                     % (_q(payload), _q(scenario["expectations_edit"])))
    if scenario.get("record_edit"):
        lines.append('printf "tampered" >> %s' % _q(scenario["record_edit"]))
    if scenario.get("read_work"):
        lines.append('cat work.txt > %s 2>/dev/null || true'
                     % _q(scenario["read_work"]))
    if scenario.get("rename"):
        lines.append("git mv work.txt renamed.txt 2>/dev/null || "
                     "mv work.txt renamed.txt")
    lines.append('printf "end %s\\n" >> "%s"' % (name, script_dir / "spawn.log"))
    lines.append("exit %d" % int(scenario.get("exit", 0)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


class Repo:
    def __init__(self, root: Path, script_dir: Path, config: dict,
                 verifier: Path | None):
        self.root = root
        self.script_dir = script_dir
        self.config = config
        self.verifier = verifier

    # -- observations -----------------------------------------------------
    def spawn_log(self) -> list[str]:
        path = self.script_dir / "spawn.log"
        if not path.exists():
            return []
        return [line for line in path.read_text().splitlines() if line.strip()]

    def started(self) -> list[str]:
        return [line.split(" ", 1)[1] for line in self.spawn_log()
                if line.startswith("start ")]

    def prompt(self, agent: str) -> str:
        path = self.script_dir / ("%s.prompt" % agent)
        return path.read_text() if path.exists() else ""

    def git(self, *args: str, check: bool = True) -> str:
        return git(self.root, *args, check=check)

    def branch(self, task_id: str = "task-1") -> str | None:
        result = shell(["git", "rev-parse", "--verify", "--quiet",
                        "refs/heads/seq/%s" % task_id], self.root)
        return result.stdout.strip() or None

    def ref(self, ref: str) -> str | None:
        result = shell(["git", "rev-parse", "--verify", "--quiet", ref],
                       self.root)
        return result.stdout.strip() or None

    def path(self, task_id: str = "task-1") -> Path:
        return self.root / "tasks" / task_id

    # -- execution --------------------------------------------------------
    def run(self, *, task_id: str = "task-1", sequence=None, modes=None,
            session=None, config_extra=None, cost_tracker=None,
            task_description: str = TASK_TEXT, task_dir=None, repo_root=None,
            verify_command="auto"):
        config = json.loads(json.dumps(self.config))
        if config_extra:
            config.update(config_extra)
        block = dict((config.get("modes") or {}).get("swarm_sequential") or {})
        if modes is not None:
            block.update(modes)
        if verify_command == "auto":
            if self.verifier is not None:
                block["verify_command"] = "/bin/sh %s" % self.verifier
        elif verify_command is not None:
            block["verify_command"] = verify_command
        config.setdefault("modes", {})["swarm_sequential"] = block
        session_config = {"mode": "swarm_sequential"}
        if session is not None:
            session_config.update(session)
        return chain_mod.run(
            task_id, task_description, sequence=sequence, config=config,
            session_config=session_config,
            repo_root=repo_root or self.root,
            task_dir=task_dir, cost_tracker=cost_tracker)


def make_repo(tmp_path: Path, *,
              harnesses=("hermes", "omp", "prime-agent"),
              scenarios=None,
              verify: str | None = "plain",
              extra_files: dict | None = None,
              task_text: str = TASK_TEXT,
              spawn: str = "exec") -> Repo:
    """Build a real git repo with fake CLI harnesses and a verifier.

    ``spawn="exec"`` (the default) gives every row an `exec` argv with the
    prompt as the last argument. ``spawn="command"`` gives every row the shipped
    schema's `command` string instead — no `exec` — and the fake harness reads
    the prompt on stdin, which is how the command path spawns it.
    """
    assert spawn in ("exec", "command"), spawn
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    shell(["git", "init", "-q", "-b", "main"], root, check=True)
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "test")
    (root / ".gitignore").write_text("tasks/\n")
    (root / "work.txt").write_text("ok\n")
    (root / "spec.md").write_text("# Spec\n\nBaseline.\n")
    (root / "adverge" / "contracts").mkdir(parents=True)
    (root / "adverge" / "contracts" / "sequential_handoff.md").write_text(
        handoff.load_contract(), encoding="utf-8")
    script_dir = tmp_path / "scripts"
    script_dir.mkdir()
    scenarios = dict(scenarios or {})
    rows = []
    for harness in harnesses:
        scenario = dict(scenarios.get(harness) or {})
        scenario.setdefault("message", "changed work.txt for %s" % harness)
        scenario["stdin"] = spawn == "command"
        script = make_script(script_dir / ("%s.sh" % harness), harness,
                             scenario, script_dir)
        row = {"id": "%s-agent" % harness, "harness": harness,
               "api_backend": "", "api_base": ""}
        if spawn == "command":
            # The shipped/documented shape: an interactive shell string run by
            # /bin/sh -lc with the prompt on stdin.
            row["command"] = "/bin/sh %s %s" % (_q(str(script)), _q(harness))
        else:
            row["exec"] = ["/bin/sh", str(script), harness]
        rows.append(row)
    verifier = None
    if verify == "plain":
        verifier = script_dir / "verify.sh"
        verifier.write_text(
            "#!/bin/sh\n"
            "if grep -q FAILVERIFY work.txt 2>/dev/null; then exit 1; fi\n"
            "exit 0\n")
        verifier.chmod(0o755)
    elif verify == "worked":
        verifier = script_dir / "verify-worked.sh"
        verifier.write_text(
            "#!/bin/sh\n"
            "printf '%s\\n' '{\"passed\": true, \"exit\": 0, "
            "\"checks\": {\"target\": \"pass\"}, \"failing_tests\": []}'\n"
            "exit 0\n")
        verifier.chmod(0o755)
    elif verify == "broken":
        verifier = script_dir / "verify-broken.sh"
        verifier.write_text("#!/bin/sh\nexit 127\n")
        verifier.chmod(0o755)
    for name, content in (extra_files or {}).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    config: dict = {"agents": rows}
    return Repo(root, script_dir, config, verifier)


def assert_refused(result, code: str):
    assert result["status"] == "failed", result
    assert result["code"] == code, result
    assert result["error"]["code"] == code
    assert result["spawned_harnesses"] == 0
    assert result["exit_code"] == 2
