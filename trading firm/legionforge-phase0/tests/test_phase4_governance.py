from legionforge_phase0.phase2_personality import build_warrior_roster
from legionforge_phase0.phase4_evolution import PerformanceSnapshot
from legionforge_phase0.phase4_governance import run_governed_genesis_cycle


def test_governed_cycle_runs_and_returns_records() -> None:
    roster = build_warrior_roster(count=5, cycle=2)
    performances = [
        PerformanceSnapshot(agent_id=agent.agent_id, pnl_usd=150.0, compliance_breaches=0, drawdown_pct=1.0)
        for agent in roster
    ]
    governed = run_governed_genesis_cycle(roster, performances, cycle=2)
    assert governed.records
    assert len(governed.records) == len(roster)
