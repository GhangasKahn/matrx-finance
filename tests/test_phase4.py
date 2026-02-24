from __future__ import annotations

from legionforge.rl.deap_engine import PromptMutationEngine
from legionforge.rl.self_play import SelfPlayArena


def test_deap_engine_returns_fitness() -> None:
    engine = PromptMutationEngine(dimensions=4)
    result = engine.evolve(generations=2, population_size=10)
    assert 0.0 <= result.fitness <= 1.0


def test_self_play_generation_runs() -> None:
    summary = SelfPlayArena().run_generation()
    assert summary.surviving_agents > 0
