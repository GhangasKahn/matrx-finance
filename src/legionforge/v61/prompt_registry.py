from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from legionforge.v61.prompt_template import PromptContext, build_warrior_prompt
from legionforge.v61.warriors import V61_WARRIORS


@dataclass(slots=True)
class PromptArtifact:
    warrior_count: int
    output_dir: Path


class WarriorPromptRegistry:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_all(self, prestige_summary: str, obsidian_summary: str) -> PromptArtifact:
        index: list[dict[str, str]] = []
        for warrior in V61_WARRIORS:
            prompt = build_warrior_prompt(
                warrior,
                PromptContext(prestige_line=prestige_summary, obsidian_line=obsidian_summary),
            )
            path = self.output_dir / f"{warrior.agent_id}.md"
            path.write_text(prompt, encoding="utf-8")
            index.append({"agent_id": warrior.agent_id, "name": warrior.name, "path": str(path)})

        (self.output_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
        return PromptArtifact(warrior_count=len(index), output_dir=self.output_dir)
