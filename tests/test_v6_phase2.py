from __future__ import annotations

from pathlib import Path

from legionforge.agents.personality import load_legion, render_system_prompt
from legionforge.v6.prestige import PrestigeLevel, PrestigeProfile


def test_prompt_includes_constitution() -> None:
    agents = load_legion(Path("src/legionforge/agents/legion_core.json"))
    prompt = render_system_prompt(agents[0], prestige_context="score=3333")
    assert "LEGIONFORGE CONSTITUTION" in prompt
    assert "BILL OF RIGHTS FOR WARRIORS" in prompt


def test_prestige_level_thresholds() -> None:
    profile = PrestigeProfile(agent_id="a", prestige_score=7600)
    assert profile.level == PrestigeLevel.GOD_KING
