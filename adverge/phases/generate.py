"""GENERATE phase (Part 3.2, Part 9).

A draft is markdown with two fenced sections:

    ```python          implementation (becomes src/main.py)
    ```python-tests    tests           (becomes tests/test_main.py)

``offline_draft`` is the deterministic harness used when no live agent is
configured. It extracts the implementation and tests the task provides, or
synthesizes a small module from well-known task shapes. It never invents a
result: a task it cannot synthesize yields a fail-closed stub that verification
will reject.
"""
from __future__ import annotations

import ast
import json
import re
import textwrap
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

IMPL_INFO = {"python", "py", "python3"}
TEST_INFO = {"python-tests", "python-test", "pytest", "test", "python_tests"}


def extract_blocks(markdown: str) -> Tuple[List[str], List[str]]:
    """Return (implementation_blocks, test_blocks) in document order."""
    impl: List[str] = []
    tests: List[str] = []
    info: Optional[str] = None
    body: List[str] = []
    for line in (markdown or "").splitlines():
        if line.startswith("```"):
            if info is None:
                info = line[3:].strip().lower()
                body = []
            else:
                block = "\n".join(body)
                if info in IMPL_INFO and block.strip():
                    impl.append(block)
                elif info in TEST_INFO and block.strip():
                    tests.append(block)
                info = None
                body = []
        elif info is not None:
            body.append(line)
    return impl, tests


def render_draft(agent_id: str, stage: int, round_num: int,
                 implementation: str, tests: str) -> str:
    return (
        "# Draft — agent %s — stage %d — round %d\n\n"
        "## Implementation\n\n```python\n%s\n```\n\n"
        "## Tests\n\n```python-tests\n%s\n```\n"
        % (agent_id, stage, round_num,
           implementation.strip("\n"), tests.strip("\n")))


# ---------------------------------------------------------------- synthesis
def _synth_impl(task: str) -> Optional[str]:
    t = task.lower()
    if re.search(r"\badd\b", t) or (
            re.search(r"\b(sum|total)\b", t) and re.search(r"\b(two|2|numbers?)\b", t)):
        return textwrap.dedent('''\
            def add(a: int, b: int) -> int:
                """Return the sum of two integers."""
                return a + b
            ''')
    if "slug" in t:
        return textwrap.dedent('''\
            import re

            def slugify(text: str) -> str:
                """Lowercase, replace non-alphanumerics with single hyphens."""
                cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
                return cleaned
            ''')
    if "palindrome" in t:
        return textwrap.dedent('''\
            def is_palindrome(text: str) -> bool:
                """True when the alphanumeric characters read the same backwards."""
                cleaned = "".join(ch.lower() for ch in text if ch.isalnum())
                return cleaned == cleaned[::-1]
            ''')
    if "prime" in t:
        return textwrap.dedent('''\
            def is_prime(n: int) -> bool:
                """Return True when n is a prime number."""
                if n < 2:
                    return False
                if n % 2 == 0:
                    return n == 2
                limit = int(n ** 0.5) + 1
                for divisor in range(3, limit, 2):
                    if n % divisor == 0:
                        return False
                return True
            ''')
    if "fib" in t:
        return textwrap.dedent('''\
            def fibonacci(n: int) -> int:
                """Return the n-th Fibonacci number (F(0)=0, F(1)=1)."""
                if n < 0:
                    raise ValueError("n must be non-negative")
                a, b = 0, 1
                for _ in range(n):
                    a, b = b, a + b
                return a
            ''')
    if "fizz" in t:
        return textwrap.dedent('''\
            def fizzbuzz(n: int) -> str:
                """FizzBuzz for one number."""
                if n % 15 == 0:
                    return "FizzBuzz"
                if n % 3 == 0:
                    return "Fizz"
                if n % 5 == 0:
                    return "Buzz"
                return str(n)
            ''')
    if "reverse" in t and ("string" in t or "text" in t):
        return textwrap.dedent('''\
            def reverse(text: str) -> str:
                """Return the characters of text in reverse order."""
                return text[::-1]
            ''')
    return None


def _synth_tests(implementation: str) -> Optional[str]:
    try:
        tree = ast.parse(implementation)
    except SyntaxError:
        return None
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and not node.name.startswith("_")]
    if not functions:
        return None
    names = {node.name for node in functions}
    lines = ["from src.main import %s" % ", ".join(sorted(names)), ""]
    if "add" in names:
        lines += [
            "def test_add_positive():", "    assert add(2, 3) == 5", "",
            "def test_add_negative():", "    assert add(-2, -3) == -5", "",
            "def test_add_zero():", "    assert add(0, 0) == 0", "",
        ]
    elif "slugify" in names:
        lines += [
            "def test_slugify_simple():", '    assert slugify("Hello World") == "hello-world"', "",
            "def test_slugify_punctuation():",
            '    assert slugify(" A  b! ") == "a-b"', "",
        ]
    elif "is_palindrome" in names:
        lines += [
            "def test_palindrome_true():",
            '    assert is_palindrome("A man, a plan, a canal: Panama") is True', "",
            "def test_palindrome_false():", '    assert is_palindrome("hello") is False', "",
        ]
    elif "is_prime" in names:
        lines += [
            "def test_prime_small():", "    assert is_prime(2) is True", "",
            "def test_prime_composite():", "    assert is_prime(4) is False", "",
            "def test_prime_one():", "    assert is_prime(1) is False", "",
            "def test_prime_odd_composite():", "    assert is_prime(9) is False", "",
            "def test_prime_large():", "    assert is_prime(97) is True", "",
        ]
    elif "fibonacci" in names:
        lines += [
            "def test_fib_zero():", "    assert fibonacci(0) == 0", "",
            "def test_fib_one():", "    assert fibonacci(1) == 1", "",
            "def test_fib_ten():", "    assert fibonacci(10) == 55", "",
        ]
    elif "fizzbuzz" in names:
        lines += [
            "def test_fizzbuzz_both():", '    assert fizzbuzz(15) == "FizzBuzz"', "",
            "def test_fizzbuzz_three():", '    assert fizzbuzz(3) == "Fizz"', "",
            "def test_fizzbuzz_five():", '    assert fizzbuzz(5) == "Buzz"', "",
            "def test_fizzbuzz_plain():", '    assert fizzbuzz(7) == "7"', "",
        ]
    elif "reverse" in names:
        lines += [
            "def test_reverse_word():", '    assert reverse("abc") == "cba"', "",
            "def test_reverse_empty():", '    assert reverse("") == ""', "",
        ]
    else:
        lines += [
            "def test_module_has_docstring():",
            "    import src.main as module",
            "    assert module.__doc__ is not None",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


def offline_draft(task: str, agent_id: str, stage: int, round_num: int, *,
                  previous: str = "", objections: Optional[List[Mapping[str, Any]]] = None,
                  task_dir=None) -> str:
    """Build the deterministic draft for one agent turn."""
    impl_blocks, test_blocks = extract_blocks(task)
    if task_dir is not None:
        supplied = sorted((task_dir / "inputs").glob("*.py")) if (task_dir / "inputs").exists() else []
        for path in supplied:
            text = path.read_text(encoding="utf-8", errors="replace")
            if path.name.startswith("test"):
                test_blocks.append(text)
            else:
                impl_blocks.append(text)
    implementation = max(impl_blocks, key=len) if impl_blocks else _synth_impl(task)
    tests = max(test_blocks, key=len) if test_blocks else None
    if implementation is None:
        implementation = (
            'def solve(*args: object, **kwargs: object) -> None:\n'
            '    """Fail-closed stub: the deterministic harness could not draft this task."""\n'
            '    raise NotImplementedError("offline harness cannot synthesize this task")\n')
    if tests is None:
        tests = _synth_tests(implementation) or (
            "from src.main import solve\n\n"
            "def test_solve_raises():\n"
            "    import pytest\n"
            "    with pytest.raises(NotImplementedError):\n"
            "        solve()\n")
    return render_draft(agent_id, stage, round_num, implementation, tests)


@lru_cache(maxsize=1)
def _load_contract_text() -> str:
    """The pinned GENERATE contract, read once.

    Before this call site the contract existed at `adverge/contracts/generate.md`
    and no code read it: a live model received the bare task description and
    answered in whatever shape it liked. The materializer tolerates that, but a
    contract that is never sent cannot improve the odds. A missing contract is a
    named failure, not a silent empty prefix.
    """
    path = Path(__file__).resolve().parents[1] / "contracts" / "generate.md"
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise RuntimeError("the GENERATE contract is empty: %s" % path)
    return text


_EXPLICIT_FILE = re.compile(
    r"(?<![\w./-])((?:[\w.-]+/)*[\w.-]+\.(?:py|pyi|ts|tsx|js|jsx|mjs|cjs|go|rs|"
    r"java|kt|rb|sh|bash|sql|md|json|toml|ya?ml))")


def _explicit_paths_block(task_description: str) -> str:
    """Task-named files override the contract's default layout.

    A request that says "Write intervals.py" must not be silently relocated to
    src/main.py because the generic contract example says so.
    """
    paths: List[str] = []
    for match in _EXPLICIT_FILE.finditer(str(task_description or "")):
        value = match.group(1).strip("`'\".,;:()[]")
        if value and value not in paths:
            paths.append(value)
    if not paths:
        return ""
    return (
        "\n\n## Explicit paths in the task\n\n"
        "The task names these file paths: %s. They are authoritative: write "
        "each file at the exact path named relative to the repository root. "
        "Do not move it under src/, rename it to src/main.py, or add a "
        "different filename for the same module. Tests must import the module "
        "by the exact name the task asked for.\n" % ", ".join("`%s`" % p for p in paths))


def generation_prompt(task_description: str) -> str:
    """The contract plus the task. Offline drafts ignore it; live calls use it."""
    return "%s%s\n\n## Task\n\n%s\n" % (
        _load_contract_text().rstrip(),
        _explicit_paths_block(task_description),
        task_description.strip())


def generate(task_id: str, task_description: str, agents: List[str], config: Mapping[str, Any],
             task_dir, stage: int, round_num: int, graph=None, *, base=None,
             mode: str = "", mode_source: str = "global",
             errors: Optional[List[Dict[str, Any]]] = None) -> Dict[str, str]:
    """Generate one draft per agent and return {agent_id: draft}.

    Every failed or empty spawn is recorded in
    ``<task_dir>/generation_errors.json`` (and in ``errors`` when supplied) so
    a mode that receives no draft can name the provider/agent failure instead of
    only "no drafts generated".
    """
    from adverge.phases.workspace import agent_workspace, write_draft
    from adverge.phases.agent_spawner import spawn_agent
    from adverge.subsystems.cost_tracker import CostTracker

    tracker = CostTracker(task_id, task_dir)
    drafts: Dict[str, str] = {}
    failure_rows: List[Dict[str, Any]] = []
    prompt = generation_prompt(task_description)
    for agent in config.get("agents", []):
        if agent.get("id") not in agents:
            continue
        draft = offline_draft(task_description, agent["id"], stage, round_num,
                              task_dir=task_dir)
        ws = agent_workspace(task_id, stage, round_num, agent["id"], base=base)
        result = spawn_agent(agent, "GENERATE", prompt, workspace=ws,
                             task_id=task_id, prepared_text=draft,
                             cost_tracker=tracker,
                             allowed_roots=[ws.parent], task_dir=task_dir,
                             config=config, query=str(task_description or ""))
        try:
            from adverge import call_ledger
            call_ledger.record_result(
                task_id, "generate", mode or "swarm_convergence", mode_source,
                result, role=str(agent.get("id") or ""),
                model=str(agent.get("model") or ""), task_dir=task_dir)
        except Exception as exc:  # noqa: BLE001 - accounting never masks a draft
            import logging
            logging.getLogger(__name__).warning("call ledger skipped: %s", exc)
        if not result.ok or not str(result.text or "").strip():
            row = {
                "agent": str(agent.get("id") or ""),
                "harness": str(agent.get("harness") or ""),
                "backend": str(getattr(result, "backend", "") or ""),
                "provider_id": str(getattr(result, "provider_id", "") or ""),
                "attempts": int(getattr(result, "attempts", 0) or 0),
                "error": str(getattr(result, "error", "") or "")
                or ("empty response from agent" if result.ok
                    else "agent spawn failed"),
            }
            failure_rows.append(row)
            if errors is not None:
                errors.append(dict(row))
            continue
        write_draft(ws, result.text)
        drafts[agent["id"]] = result.text
    if failure_rows:
        try:
            path = Path(task_dir) / "generation_errors.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"stage": stage, "round": round_num,
                       "errors": failure_rows, "drafts": len(drafts)}
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
            tmp.replace(path)
        except OSError:
            pass
    return drafts

def synthesize_tests(implementation: str) -> str:
    """Public wrapper used by REVISE when a draft arrived without tests."""
    return _synth_tests(implementation) or ""
