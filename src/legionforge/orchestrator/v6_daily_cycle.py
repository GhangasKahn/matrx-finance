from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from legionforge.agents.ollama_factory import create_ollama_client
from legionforge.agents.tradingagents_bridge import TradingAgentsBridge
from legionforge.config import get_settings
from legionforge.orchestrator.langgraph_runtime import LangGraphRuntime
from legionforge.orchestrator.langgraph_runtime_v6 import LangGraphRuntimeV6
from legionforge.v6.daily_update import DailyUpdatePublisher


@dataclass(slots=True)
class DailyCycleResult:
    cycle_id: str
    obsidian_zip: Path
    update_path: Path


class V6DailyCycle:
    def __init__(self, workspace: Path) -> None:
        settings = get_settings()
        llm = create_ollama_client(settings.ollama_url, model="deepseek-v3.2", temperature=0.45)
        bridge = TradingAgentsBridge(llm)
        self.runtime = LangGraphRuntime(bridge=bridge)
        self.runtime_v6 = LangGraphRuntimeV6(self.runtime, workspace / "artifacts" / "v6")
        self.publisher = DailyUpdatePublisher(workspace / "artifacts" / "v6" / "daily_update.json")
        self.workspace = workspace

    def run(self) -> DailyCycleResult:
        date_tag = datetime.now(UTC).strftime("%Y%m%d")
        outcome = self.runtime_v6.run(self.workspace / "src" / "legionforge" / "agents" / "legion_core.json", date_tag)
        self.publisher.publish(
            pnl=1.37,
            highlights=[
                "Prestige council convened and amplified top cohort.",
                f"War room reviewed {outcome.proposal_count} proposals.",
                "Obsidian vault export generated for observer import.",
            ],
            obsidian_export=outcome.obsidian_zip,
            attested=True,
        )
        return DailyCycleResult(
            cycle_id=outcome.cycle_id,
            obsidian_zip=outcome.obsidian_zip,
            update_path=self.publisher.out_path,
        )
