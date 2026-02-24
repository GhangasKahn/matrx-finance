from __future__ import annotations

from legionforge.v61.prompt_registry import WarriorPromptRegistry
from legionforge.v61.warriors import V61_WARRIORS


def test_prompt_registry_generates_all(tmp_path) -> None:
    artifact = WarriorPromptRegistry(tmp_path).generate_all("prestige", "obsidian")
    assert artifact.warrior_count == len(V61_WARRIORS)
    assert (tmp_path / "index.json").exists()
