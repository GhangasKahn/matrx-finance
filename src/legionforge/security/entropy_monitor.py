from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(slots=True)
class EntropySnapshot:
    entropy: float
    drift_score: float
    within_bounds: bool


class EntropyMonitor:
    def __init__(self, min_entropy: float = 0.2, max_drift: float = 2.5) -> None:
        self.min_entropy = min_entropy
        self.max_drift = max_drift

    def evaluate(self, probabilities: list[float], drift_score: float) -> EntropySnapshot:
        p = [max(1e-12, min(1.0, x)) for x in probabilities]
        total = sum(p)
        p = [x / total for x in p]
        entropy = -sum(x * math.log(x, 2) for x in p)
        within = entropy >= self.min_entropy and drift_score <= self.max_drift
        return EntropySnapshot(entropy=entropy, drift_score=drift_score, within_bounds=within)
