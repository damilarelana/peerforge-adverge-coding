"""Iterated prisoner's dilemma arena (Part 32).

Runs round-robin strategies with a fixed round count and deterministic payoff.
Strategies are plain callables over history, so the arena can also host the
generated strategies the modes produce.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

COOPERATE, DEFECT = "C", "D"
PAYOFF = {(COOPERATE, COOPERATE): (3, 3), (COOPERATE, DEFECT): (0, 5),
          (DEFECT, COOPERATE): (5, 0), (DEFECT, DEFECT): (1, 1)}


@dataclass
class Strategy:
    name: str
    policy: Callable[[Sequence[Tuple[str, str]]], str]

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("strategy name is required")
        if not callable(self.policy):
            raise ValueError("policy must be callable")

    def move(self, history: Sequence[Tuple[str, str]]) -> str:
        choice = self.policy(history)
        if choice not in (COOPERATE, DEFECT):
            raise ValueError("strategy %s returned %r" % (self.name, choice))
        return choice


def always(move: str) -> Strategy:
    return Strategy("always-" + move, lambda history: move)


def tit_for_tat() -> Strategy:
    def policy(history: Sequence[Tuple[str, str]]) -> str:
        return COOPERATE if not history else history[-1][1]
    return Strategy("tit-for-tat", policy)


def grim_trigger() -> Strategy:
    def policy(history: Sequence[Tuple[str, str]]) -> str:
        return DEFECT if any(opponent == DEFECT for _, opponent in history) else COOPERATE
    return Strategy("grim-trigger", policy)


def play(left: Strategy, right: Strategy, *, rounds: int = 20) -> Dict[str, Any]:
    if rounds < 1:
        raise ValueError("rounds must be >= 1")
    left_history: List[Tuple[str, str]] = []
    right_history: List[Tuple[str, str]] = []
    score_left = score_right = 0
    for _ in range(rounds):
        left_move = left.move(left_history)
        right_move = right.move(right_history)
        gain_left, gain_right = PAYOFF[(left_move, right_move)]
        score_left += gain_left
        score_right += gain_right
        left_history.append((left_move, right_move))
        right_history.append((right_move, left_move))
    return {"left": left.name, "right": right.name, "rounds": rounds,
            "left_score": score_left, "right_score": score_right,
            "winner": left.name if score_left > score_right else
                      right.name if score_right > score_left else "tie"}


def tournament(strategies: Sequence[Strategy], *, rounds: int = 20) -> Dict[str, Any]:
    scores: Dict[str, int] = {strategy.name: 0 for strategy in strategies}
    results = []
    for index, left in enumerate(strategies):
        for right in strategies[index + 1:]:
            match = play(left, right, rounds=rounds)
            scores[left.name] += match["left_score"]
            scores[right.name] += match["right_score"]
            results.append(match)
    ranked = sorted(scores.items(), key=lambda row: (-row[1], row[0]))
    return {"matches": results, "scores": dict(ranked),
            "winner": ranked[0][0] if ranked else None}
