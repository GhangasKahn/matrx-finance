from __future__ import annotations

from dataclasses import dataclass

from legionforge.config import Settings
from legionforge.security.opa_policy import OPAClient
from legionforge.warroom.consensus import ConsensusOutcome


@dataclass(slots=True)
class VerificationResult:
    allow: bool
    reasons: list[str]


class VerifierInquisitor:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.opa = OPAClient(settings.opa_url)

    def verify(self, consensus: ConsensusOutcome, attested: bool) -> VerificationResult:
        payload = {
            "attested": attested,
            "consensus_votes": consensus.approvals,
            "min_consensus": self.settings.min_consensus,
            "execution_mode": self.settings.execution_mode,
            "live_trading_enabled": self.settings.live_trading,
        }
        allow, denied = self.opa.allow_trade(payload)
        if not consensus.passed:
            denied.append(
                f"consensus failed approvals={consensus.approvals} threshold={consensus.threshold}"
            )
            allow = False
        return VerificationResult(allow=allow, reasons=denied)
