from __future__ import annotations

from legionforge.agents.ollama_factory import OllamaClient
from legionforge.config import Settings
from legionforge.v61.model_router import FlagshipModelRouter


class DummyOllama(OllamaClient):
    def __init__(self) -> None:
        pass

    def generate(self, prompt: str, system: str | None = None) -> str:
        return "local_ok"


class FakeGrok:
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return "grok_ok"


def test_flagship_router_uses_grok_when_eligible(tmp_path) -> None:
    settings = Settings(
        LEGIONFORGE_MODEL_STATE_DB_PATH=str(tmp_path / "state.db"),
        LEGIONFORGE_FLAGSHIP_PRESTIGE_THRESHOLD=8000,
        LEGIONFORGE_FLAGSHIP_AGENT_COUNT=5,
    )
    router = FlagshipModelRouter(settings, DummyOllama())
    router.grok = FakeGrok()
    router.register_agent("a1", "grok", "grok-4.20", 9100, "m1", "p1")
    routed = router.route("a1", "prompt", "sys", high_stakes=True)
    assert routed.provider == "grok"
    assert routed.content == "grok_ok"


def test_flagship_router_falls_back_to_local(tmp_path) -> None:
    settings = Settings(LEGIONFORGE_MODEL_STATE_DB_PATH=str(tmp_path / "state.db"))
    router = FlagshipModelRouter(settings, DummyOllama())
    router.register_agent("a2", "ollama", "qwen3-70b", 3000, "m2", "p2")
    routed = router.route("a2", "prompt", "sys", high_stakes=True)
    assert routed.provider == "ollama"
    assert routed.content == "local_ok"
