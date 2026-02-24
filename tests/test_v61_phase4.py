from __future__ import annotations

from pathlib import Path

from legionforge.agents.apothecary import ApothecaryHealer, PopulationMember


def test_apothecary_v61_culling_bounds(tmp_path: Path) -> None:
    healer = ApothecaryHealer(vault_dir=tmp_path)
    pop = [PopulationMember(agent_id=f"a{i}", score=1-i*0.02, prompt_temperature=0.9, prestige_score=2000+i) for i in range(20)]
    outcome = healer.cull_mutate_and_distill(pop, kill_fraction=0.4, mutate_fraction=0.3)
    assert len(outcome.survivors) < len(pop)
    assert len(outcome.distillation_log) >= 1
