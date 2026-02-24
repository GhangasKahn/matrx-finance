from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from legionforge.agents.personality import load_legion
from legionforge.orchestrator.langgraph_runtime import LangGraphRuntime
from legionforge.v6.obsidian import ObsidianScribe, write_obsidian_manifest
from legionforge.v6.prestige import PrestigeDelta, PrestigeEngine, PrestigeProfile


@dataclass(slots=True)
class V6CycleOutcome:
    cycle_id: str
    proposal_count: int
    decision_symbol: str | None
    obsidian_zip: Path


class LangGraphRuntimeV6:
    """Composes existing runtime with v6 prestige + obsidian exports."""

    def __init__(self, base_runtime: LangGraphRuntime, out_dir: Path) -> None:
        self.base_runtime = base_runtime
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.prestige_engine = PrestigeEngine()
        self.scribe = ObsidianScribe(self.out_dir / "obsidian")

    def run(self, legion_json_path: Path, date_tag: str) -> V6CycleOutcome:
        state = self.base_runtime.run_cycle(max_loops=2)
        agents = load_legion(legion_json_path)
        profiles = []
        for idx, agent in enumerate(agents[:12]):
            profile = PrestigeProfile(agent_id=agent.id, prestige_score=800 + idx * 120)
            delta = PrestigeDelta(
                edge_contribution=5 + idx * 0.5,
                breakthroughs=1 if idx % 3 == 0 else 0,
                crucible_survival=0.9,
                alliances=10 + idx,
                risk_adjusted_profit=0.03,
            )
            self.prestige_engine.apply(profile, delta)
            profiles.append(profile)

        evolution_log = [f"Cycle {state.cycle_id} ran with {len(state.proposals)} proposals"]
        strategy_notes = [proposal.claim for proposal in state.proposals]

        export = self.scribe.export_daily_vault(date_tag, profiles, evolution_log, strategy_notes)
        write_obsidian_manifest(self.out_dir / "obsidian_manifest.json", export)

        return V6CycleOutcome(
            cycle_id=state.cycle_id,
            proposal_count=len(state.proposals),
            decision_symbol=state.selected_decision.symbol if state.selected_decision else None,
            obsidian_zip=export.zip_path,
        )
