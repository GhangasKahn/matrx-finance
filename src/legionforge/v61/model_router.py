from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from legionforge.agents.grok_client import GrokClient, GrokConfig
from legionforge.agents.ollama_factory import OllamaClient
from legionforge.config import Settings
from legionforge.security.sealed_secrets import SealedSecretLoader
from legionforge.v61.model_state import AgentModelState, ModelStateStore


@dataclass(slots=True)
class RoutedResponse:
    provider: str
    model: str
    content: str


class FlagshipModelRouter:
    """Routes flagship high-stakes decisions to Grok for top prestige agents."""

    def __init__(self, settings: Settings, ollama_client: OllamaClient) -> None:
        self.settings = settings
        self.ollama_client = ollama_client
        self.state_store = ModelStateStore(Path(settings.model_state_db_path))
        secrets = SealedSecretLoader.load()
        grok_key = secrets.grok_api_key or settings.grok_api_key
        self.grok = (
            GrokClient(
                GrokConfig(
                    api_key=grok_key,
                    model=settings.grok_model,
                    api_url=settings.grok_api_url,
                )
            )
            if grok_key
            else None
        )

    def register_agent(
        self,
        agent_id: str,
        provider: str,
        model: str,
        prestige_score: float,
        memory_ref: str,
        performance_ref: str,
    ) -> None:
        self.state_store.upsert(
            AgentModelState(
                agent_id=agent_id,
                provider=provider,
                model=model,
                prestige_score=prestige_score,
                memory_ref=memory_ref,
                performance_ref=performance_ref,
            )
        )

    def route(self, agent_id: str, prompt: str, system_prompt: str, high_stakes: bool) -> RoutedResponse:
        flagships = set(
            self.state_store.top_flagships(
                prestige_threshold=self.settings.flagship_prestige_threshold,
                limit=self.settings.flagship_agent_count,
            )
        )
        if high_stakes and agent_id in flagships and self.grok is not None:
            try:
                content = self.grok.generate(system_prompt=system_prompt, user_prompt=prompt)
            except Exception as exc:
                content = f"grok_unavailable:{exc}"
            state = self.state_store.get(agent_id)
            model_name = state.model if state else self.settings.grok_model
            return RoutedResponse(provider="grok", model=model_name, content=content)

        try:
            content = self.ollama_client.generate(prompt=prompt, system=system_prompt)
        except Exception as exc:
            content = f"ollama_unavailable:{exc}"
        state = self.state_store.get(agent_id)
        model_name = state.model if state else "local"
        return RoutedResponse(provider="ollama", model=model_name, content=content)
