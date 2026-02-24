from __future__ import annotations

from pathlib import Path

from legionforge.agents.personality import load_legion, render_system_prompt


def test_personality_registry_and_prompt() -> None:
    agents = load_legion(Path("src/legionforge/agents/legion_core.json"))
    assert len(agents) == 25
    prompt = render_system_prompt(agents[0])
    assert "Legion Non-Negotiables" in prompt
    assert agents[0].oath in prompt
