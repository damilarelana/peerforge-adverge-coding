"""Particle filter (Part 30, Part 202).

Weighted hypotheses with seeded resampling. Weights must be finite and
non-negative; a particle whose weight collapses to zero is removed rather than
kept as if it still explained the evidence.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence

DEFAULT_SEED = 42


@dataclass
class Particle:
    hypothesis: str
    weight: float = 1.0

    def __post_init__(self) -> None:
        if not self.hypothesis.strip():
            raise ValueError("hypothesis is required")
        if not math.isfinite(self.weight) or self.weight < 0:
            raise ValueError("weight must be finite and non-negative")


@dataclass
class Filter:
    particles: List[Particle] = field(default_factory=list)
    seed: int = DEFAULT_SEED

    def add(self, hypothesis: str, weight: float = 1.0) -> Particle:
        particle = Particle(hypothesis, weight)
        self.particles.append(particle)
        return particle

    def normalise(self) -> List[Particle]:
        total = sum(particle.weight for particle in self.particles)
        if total <= 0:
            raise ValueError("all weights are zero; no hypothesis explains the evidence")
        for particle in self.particles:
            particle.weight = round(particle.weight / total, 8)
        return self.particles

    def resample(self) -> List[Particle]:
        self.normalise()
        rng = random.Random(self.seed)
        cumulative = []
        running = 0.0
        for particle in self.particles:
            running += particle.weight
            cumulative.append(running)
        survivors: List[Particle] = []
        for _ in range(len(self.particles)):
            ticket = rng.random()
            for index, edge in enumerate(cumulative):
                if ticket <= edge:
                    survivors.append(Particle(self.particles[index].hypothesis))
                    break
        self.seed += 1
        self.particles = survivors
        return survivors

    def belief(self) -> Dict[str, Any]:
        stats: Dict[str, float] = {}
        total = sum(particle.weight for particle in self.particles) or 1.0
        for particle in self.particles:
            stats[particle.hypothesis] = round(
                stats.get(particle.hypothesis, 0.0) + particle.weight / total, 6)
        ranked = sorted(stats.items(), key=lambda row: (-row[1], row[0]))
        return {"beliefs": dict(ranked), "top": ranked[0][0] if ranked else None,
                "particles": len(self.particles), "seed": self.seed}
