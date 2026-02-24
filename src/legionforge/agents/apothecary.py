from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tempfile

from legionforge.v6.ancestral_vault import AncestralVault


@dataclass(slots=True)
class PopulationMember:
    agent_id: str
    score: float
    prompt_temperature: float
    prestige_score: float = 0.0


@dataclass(slots=True)
class CullOutcome:
    survivors: list[PopulationMember]
    kill_log: list[str]
    distillation_log: list[str]


class ApothecaryHealer:
    """Kills weak performers, mutates survivors, and preserves distilled innovations."""

    def __init__(self, vault_dir: Path | None = None) -> None:
        default_vault = Path(tempfile.gettempdir()) / "legionforge" / "ancestral_vault"
        self.vault = AncestralVault(vault_dir or default_vault)

    def cull_and_mutate(self, population: list[PopulationMember]) -> tuple[list[PopulationMember], list[str]]:
        outcome = self.cull_mutate_and_distill(population)
        return outcome.survivors, outcome.kill_log

    def cull_mutate_and_distill(
        self,
        population: list[PopulationMember],
        kill_fraction: float = 0.40,
        mutate_fraction: float = 0.30,
    ) -> CullOutcome:
        if not population:
            return CullOutcome([], [], [])

        ranked = sorted(
            population,
            key=lambda item: (item.score, item.prestige_score),
            reverse=True,
        )
        n = len(ranked)
        kill_n = max(1, int(n * max(0.30, min(0.50, kill_fraction))))
        mutate_n = max(1, int((n - kill_n) * max(0.10, min(0.50, mutate_fraction))))

        killed = ranked[-kill_n:]
        survivors = ranked[:-kill_n]
        mutation_targets = survivors[:mutate_n]

        for member in mutation_targets:
            member.prompt_temperature = min(1.2, max(0.1, member.prompt_temperature + 0.08))
            member.prestige_score = min(10_000.0, member.prestige_score + 35.0)

        kill_log = [f"killed:{m.agent_id}:score={m.score:.4f}:prestige={m.prestige_score:.1f}" for m in killed]

        distillation_log: list[str] = []
        for member in killed:
            distilled = self.vault.distill(
                member.agent_id,
                innovations=[
                    f"score_signature={member.score:.6f}",
                    f"temperature={member.prompt_temperature:.4f}",
                    f"prestige={member.prestige_score:.2f}",
                ],
            )
            erasure = self.vault.erase(member.agent_id)
            distillation_log.append(
                f"distilled:{distilled.agent_id}:{distilled.embedding_hash[:12]}:erased:{erasure.proof_hash[:12]}"
            )

        return CullOutcome(
            survivors=survivors,
            kill_log=kill_log,
            distillation_log=distillation_log,
        )
