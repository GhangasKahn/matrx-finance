from __future__ import annotations

from legionforge.security.entropy_monitor import EntropyMonitor
from legionforge.security.kill_switch import AttestedKillSwitch


def test_entropy_monitor() -> None:
    snapshot = EntropyMonitor().evaluate([0.5, 0.5], drift_score=0.4)
    assert snapshot.within_bounds


def test_kill_switch_blocks_unattested() -> None:
    ks = AttestedKillSwitch()
    state = ks.evaluate(attested=False, policy_allow=True, entropy_ok=True)
    assert state.active
