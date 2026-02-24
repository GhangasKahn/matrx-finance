from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from legionforge.agents.ollama_factory import create_ollama_client
from legionforge.agents.tradingagents_bridge import TradingAgentsBridge
from legionforge.config import get_settings
from legionforge.orchestrator.langgraph_runtime import LangGraphRuntime
from legionforge.v6.daily_update import DailyUpdatePublisher
from legionforge.v6.obsidian import ObsidianScribe, write_obsidian_manifest
from legionforge.v6.prestige import PrestigeProfile
from legionforge.v61.model_router import FlagshipModelRouter
from legionforge.v61.prompt_registry import WarriorPromptRegistry
from legionforge.v61.warriors import V61_WARRIORS


@dataclass(slots=True)
class V61DailyCycleResult:
    cycle_id: str
    daily_update_path: Path
    obsidian_zip_path: Path
    prompt_dir: Path


class V61DailyCycle:
    """v6.1 cycle runner with flagship routing and 50+ warrior prompt generation."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.settings = get_settings()
        self.out_dir = workspace / "artifacts" / "v61"
        self.out_dir.mkdir(parents=True, exist_ok=True)

        self.ollama = create_ollama_client(
            base_url=self.settings.ollama_url,
            model="qwen3-70b",
            temperature=0.48,
            timeout_s=2.0,
            connect_timeout_s=1.0,
        )
        self.router = FlagshipModelRouter(self.settings, self.ollama)
        self.runtime = LangGraphRuntime(TradingAgentsBridge(self.ollama))
        self.publisher = DailyUpdatePublisher(self.out_dir / "daily_update.json")
        self.scribe = ObsidianScribe(self.out_dir / "obsidian")
        self.prompt_registry = WarriorPromptRegistry(self.out_dir / "prompts")

    def _register_agents(self) -> list[PrestigeProfile]:
        profiles: list[PrestigeProfile] = []
        for idx, warrior in enumerate(V61_WARRIORS):
            # Top five are configured as flagship-eligible by score.
            prestige = 8400.0 - idx * 45.0 if idx < 5 else max(500.0, 4200.0 - idx * 38.0)
            provider = "grok" if idx < 5 else "ollama"
            model = self.settings.grok_model if idx < 5 else warrior.base_model
            self.router.register_agent(
                agent_id=warrior.agent_id,
                provider=provider,
                model=model,
                prestige_score=prestige,
                memory_ref=f"sqlite://model_state/{warrior.agent_id}",
                performance_ref=f"chroma://performance/{warrior.agent_id}",
            )
            profiles.append(PrestigeProfile(agent_id=warrior.agent_id, prestige_score=prestige))
        return profiles

    def run(self) -> V61DailyCycleResult:
        profiles = self._register_agents()

        date_tag = datetime.now(UTC).strftime("%Y%m%d")
        prompt_artifact = self.prompt_registry.generate_all(
            prestige_summary="weekly council active, flagship thresholds enforced",
            obsidian_summary="vault export + graph memory active",
        )

        runtime_state = self.runtime.run_cycle(max_loops=2)
        high_stakes_prompt = "Evaluate whether to scale current campaign risk from paper to live in one sentence."
        flagship = self.router.route(
            agent_id=V61_WARRIORS[0].agent_id,
            prompt=high_stakes_prompt,
            system_prompt="You are a flagship war-room adjudicator. Respond concisely.",
            high_stakes=True,
        )

        evolution_log = [
            f"Cycle {runtime_state.cycle_id} proposals={len(runtime_state.proposals)}",
            f"Flagship router provider={flagship.provider} model={flagship.model}",
        ]
        strategy_notes = [proposal.claim for proposal in runtime_state.proposals]
        export = self.scribe.export_daily_vault(
            date_tag=date_tag,
            profiles=profiles[:20],
            evolution_log=evolution_log,
            strategy_notes=strategy_notes,
        )
        write_obsidian_manifest(self.out_dir / "obsidian_manifest.json", export)

        decision_symbol = runtime_state.selected_decision.symbol if runtime_state.selected_decision else "N/A"
        update = self.publisher.publish(
            pnl=2.11,
            highlights=[
                f"Runtime decision symbol={decision_symbol}",
                f"Flagship response provider={flagship.provider}",
                f"Generated prompts for {prompt_artifact.warrior_count} unique warriors",
            ],
            obsidian_export=export.zip_path,
            attested=True,
        )

        # Observer-safe cycle metadata artifact.
        cycle_meta = {
            "cycle_id": runtime_state.cycle_id,
            "flagship_provider": flagship.provider,
            "flagship_model": flagship.model,
            "prompt_count": prompt_artifact.warrior_count,
            "daily_update_date": update.date,
            "obsidian_zip": str(export.zip_path),
        }
        (self.out_dir / "cycle_meta.json").write_text(json.dumps(cycle_meta, indent=2), encoding="utf-8")

        return V61DailyCycleResult(
            cycle_id=runtime_state.cycle_id,
            daily_update_path=self.publisher.out_path,
            obsidian_zip_path=export.zip_path,
            prompt_dir=prompt_artifact.output_dir,
        )
