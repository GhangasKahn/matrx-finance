from legionforge_phase0.phase2_personality import build_warrior_roster
from legionforge_phase0.phase4_evolution import PerformanceSnapshot, run_evolution_cycle


def test_evolution_spawns_agents_for_high_prestige() -> None:
    roster = build_warrior_roster(count=3, cycle=1)
    performances = [
        PerformanceSnapshot(agent_id=agent.agent_id, pnl_usd=100.0, compliance_breaches=0, drawdown_pct=1.0)
        for agent in roster
    ]
    outcome = run_evolution_cycle(roster, performances, cycle=1)
    assert len(outcome.spawned_agents) >= 1
    assert not outcome.culled_generators
