from __future__ import annotations

from legionforge.v6.phalanx import SpartanGateInput
from legionforge.warroom.spartan_phalanx_gate import WarRoomPhalanxGate


def test_live_requires_physical_key_in_gate() -> None:
    payload = SpartanGateInput(
        attested=True,
        verifier_quorum=True,
        consensus_approvals=5,
        consensus_threshold=4,
        risk_within_bounds=True,
        drawdown=0.01,
        max_drawdown=0.08,
        slippage_bps=2.0,
        max_slippage_bps=8.0,
        liquidity_ok=True,
        exposure_ok=True,
        secrets_sealed=True,
        model_policy_ok=True,
        physical_key_authenticated=False,
        execution_mode="live",
    )
    verdict = WarRoomPhalanxGate().vet(payload)
    assert not verdict.allow
    assert "physical_key" in verdict.failed_layers
