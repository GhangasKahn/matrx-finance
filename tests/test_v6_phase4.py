from __future__ import annotations

from pathlib import Path

from legionforge.agents.apothecary import ApothecaryHealer, PopulationMember


def test_apothecary_distills_and_erases(tmp_path: Path) -> None:
    healer = ApothecaryHealer(vault_dir=tmp_path)
    population = [
        PopulationMember(agent_id=f"a{i}", score=1.0 - i * 0.05, prompt_temperature=0.9, prestige_score=1000 + i)
        for i in range(10)
    ]
    outcome = healer.cull_mutate_and_distill(population, kill_fraction=0.4)
    assert len(outcome.kill_log) >= 3
    assert len(outcome.distillation_log) >= 3
    assert any(p.name.startswith("distilled-") for p in tmp_path.iterdir())
