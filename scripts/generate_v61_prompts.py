from __future__ import annotations

from pathlib import Path

from legionforge.v61.prompt_registry import WarriorPromptRegistry


def main() -> None:
    out_dir = Path("artifacts/v61_1/prompts")
    artifact = WarriorPromptRegistry(out_dir).generate_all(
        prestige_summary="v6.1 council enabled",
        obsidian_summary="graph-memory export enabled",
    )
    print({"count": artifact.warrior_count, "output_dir": str(artifact.output_dir)})


if __name__ == "__main__":
    main()
