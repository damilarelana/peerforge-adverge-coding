"""Focus monitor (Parts 165, 325).

The monitor runs the registered detectors, takes the strongest signal, maps it
to an intervention, and stops everything if the kill switch is engaged. It is
observational: it returns a report, and the caller decides how to act.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from adverge.sentinel.base import Observation
from adverge.sentinel.intervention import Intervention, for_score
from adverge.sentinel.kill_switch import KillSwitch
from adverge.sentinel.registry import DetectorRegistry
from adverge.sentinel.signals import worst


@dataclass
class MonitorReport:
    signals: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Dict[str, str]] = field(default_factory=list)
    score: float = 0.0
    severity: str = "info"
    intervention: Optional[Intervention] = None
    kill_switched: bool = False

    @property
    def ok(self) -> bool:
        return not self.kill_switched and self.severity != "critical"

    def as_dict(self) -> Dict[str, Any]:
        return {"signals": self.signals, "errors": self.errors,
                "score": self.score, "severity": self.severity,
                "intervention": self.intervention.as_dict()
                if self.intervention else None,
                "kill_switched": self.kill_switched, "ok": self.ok}


class FocusMonitor:
    def __init__(self, registry: DetectorRegistry, *,
                 kill_switch: Optional[KillSwitch] = None):
        self.registry = registry
        self.kill_switch = kill_switch

    def observe(self, observation: Observation) -> MonitorReport:
        if self.kill_switch is not None and self.kill_switch.engaged():
            return MonitorReport(
                score=1.0, severity="critical",
                intervention=Intervention("stop", "kill switch engaged", True, 1.0),
                kill_switched=True)
        result = self.registry.run(observation)
        signals = list(result["signals"])
        score = max((float(signal.get("score", 0.0)) for signal in signals),
                    default=0.0)
        return MonitorReport(signals=signals, errors=result["errors"],
                             score=round(score, 4),
                             severity=worst(signals) if signals else "info",
                             intervention=for_score(score) if signals else None)