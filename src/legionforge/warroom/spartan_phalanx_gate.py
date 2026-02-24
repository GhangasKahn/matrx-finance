from __future__ import annotations

from dataclasses import dataclass

from legionforge.v6.phalanx import SpartanAegisPhalanx, SpartanGateDecision, SpartanGateInput


@dataclass(slots=True)
class PhalanxVerdict:
    allow: bool
    failed_layers: list[str]


class WarRoomPhalanxGate:
    def __init__(self) -> None:
        self.phalanx = SpartanAegisPhalanx()

    def vet(self, payload: SpartanGateInput) -> PhalanxVerdict:
        decision: SpartanGateDecision = self.phalanx.evaluate(payload)
        failed = [layer.name for layer in decision.layers if not layer.passed]
        return PhalanxVerdict(allow=decision.allow, failed_layers=failed)
