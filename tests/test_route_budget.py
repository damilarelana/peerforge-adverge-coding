"""A 20 t/s provider is not a broken one (Part 369).

The pool mixes providers whose stated rates differ by five times, and every agent is
dispatched as if its provider answered at the fastest rate in the pool. These tests pin
the pacing primitives and prove the live call goes through them.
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



import sys
import time
from pathlib import Path

import pytest

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.routing.budget import (Budget, ProviderWindow, TokenBucket,  # noqa: E402
                                    estimate_tokens)


def test_an_unconfigured_provider_is_not_paced():
    bucket = TokenBucket(0)
    assert bucket.unlimited
    started = time.monotonic()
    for _ in range(100):
        bucket.take(50)
    assert time.monotonic() - started < 0.1


def test_a_stated_rate_is_honoured():
    bucket = TokenBucket(rate_per_second=200, burst=200)
    bucket.take(200)
    started = time.monotonic()
    bucket.take(100)
    assert 0.3 <= time.monotonic() - started <= 1.0


def test_a_wait_past_the_deadline_is_refused_rather_than_taken():
    bucket = TokenBucket(rate_per_second=1, burst=1)
    bucket.take(1)
    assert bucket.take(10, timeout=0.5) is False


def test_the_window_halves_on_a_429_and_grows_one_step_per_success():
    window = ProviderWindow(ceiling=8)
    window.on_rate_limit()
    assert window.limit == 4
    window.on_success()
    assert window.limit == 5
    for _ in range(9):
        window.on_rate_limit()
    assert window.limit == 1, "the window must never close completely"


def test_the_slot_releases_when_the_call_raises():
    window = ProviderWindow(ceiling=2)
    with pytest.raises(ValueError):
        with window.slot():
            raise ValueError("provider raised")
    with window.slot():
        assert window.in_flight == 1


def test_the_budget_counts_what_it_waited_for():
    budget = Budget()
    with budget.slot("provider-a", tokens=100):
        pass
    budget.note_success("provider-a")
    budget.note_rate_limit("provider-a")
    report = budget.report()["provider-a"]
    assert report["ok"] == 1 and report["rate_limited"] == 1


def test_the_token_estimate_is_never_zero():
    assert estimate_tokens("") == 1.0
    assert estimate_tokens("a" * 400) == 100.0


def test_the_live_call_holds_a_budget_slot(monkeypatch):
    from adverge.phases import agent_spawner

    used = []

    class SpySlot:
        def __init__(self, name, tokens):
            used.append((name, tokens))

        def __enter__(self):
            return True

        def __exit__(self, *exc):
            return False

    class SpyBudget:
        def __init__(self):
            self.success = 0
            self.limited = 0

        def slot(self, name, tokens=1.0):
            return SpySlot(name, tokens)

        def note_success(self, name):
            self.success += 1

        def note_rate_limit(self, name):
            self.limited += 1

    monkeypatch.setattr(agent_spawner, "_BUDGET", SpyBudget())
    monkeypatch.setattr(agent_spawner, "_http_completion",
                        lambda agent, prompt, timeout: ("draft", 3, 4))

    agent = {"id": "deepseek-flash", "_route_id": "deepseek-flash",
             "retry_behavior": "patient"}
    text, _tin, _tout, attempts = agent_spawner._live_call(
        agent, "a" * 40, timeout=30, phase="generate", task_id="t", task_dir=None)

    assert text == "draft"
    assert attempts and attempts[0].ok
    assert used and used[0][0] == "deepseek-flash"
    assert used[0][1] == estimate_tokens("a" * 40)
