from __future__ import annotations

from legionforge.v61.prompt_template import PromptContext, build_warrior_prompt
from legionforge.v61.warriors import V61_WARRIORS


def test_v61_warrior_count_and_uniqueness() -> None:
    assert len(V61_WARRIORS) >= 50
    names = [item.name for item in V61_WARRIORS]
    assert len(set(names)) == len(names)


def test_v61_prompt_contains_constitution() -> None:
    prompt = build_warrior_prompt(V61_WARRIORS[0], PromptContext("score=8200", "vault=linked"))
    assert "LEGIONFORGE CONSTITUTION" in prompt
    assert "BILL OF RIGHTS FOR WARRIORS" in prompt
