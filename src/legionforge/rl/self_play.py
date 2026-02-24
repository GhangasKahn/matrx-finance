from __future__ import annotations

from dataclasses import dataclass

from legionforge.agents.apothecary import ApothecaryHealer, PopulationMember
from legionforge.data.synthetic.doppelganger_pipeline import DoppelGANgerConfig, DoppelGANgerGenerator
from legionforge.data.synthetic.timegan_pipeline import TimeGANSyntheticConfig, TimeGANSyntheticGenerator
from legionforge.rl.deap_engine import PromptMutationEngine


@dataclass(slots=True)
class SelfPlaySummary:
    best_fitness: float
    surviving_agents: int
    kill_events: list[str]


class SelfPlayArena:
    def __init__(self) -> None:
        self.timegan = TimeGANSyntheticGenerator(TimeGANSyntheticConfig())
        self.doppel = DoppelGANgerGenerator(DoppelGANgerConfig())
        self.deap = PromptMutationEngine()
        self.apothecary = ApothecaryHealer()

    def run_generation(self) -> SelfPlaySummary:
        _price_panel = self.timegan.generate()
        _lob_panel = self.doppel.generate_lob()

        best = self.deap.evolve(generations=6, population_size=24)
        base_population = [
            PopulationMember(agent_id=f"agent_{idx:02d}", score=best.fitness - idx * 0.01, prompt_temperature=0.92)
            for idx in range(25)
        ]
        survivors, kill_log = self.apothecary.cull_and_mutate(base_population)
        return SelfPlaySummary(
            best_fitness=best.fitness,
            surviving_agents=len(survivors),
            kill_events=kill_log,
        )
