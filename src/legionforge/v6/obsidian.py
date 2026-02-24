from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from legionforge.v6.prestige import PrestigeProfile


@dataclass(slots=True)
class ObsidianExport:
    vault_path: Path
    zip_path: Path


class ObsidianScribe:
    """Generates an Obsidian-compatible vault with links, Dataview, and mind maps."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def export_daily_vault(
        self,
        date_tag: str,
        profiles: list[PrestigeProfile],
        evolution_log: list[str],
        strategy_notes: list[str],
    ) -> ObsidianExport:
        vault = self.root / f"obsidian-vault-{date_tag}"
        vault.mkdir(parents=True, exist_ok=True)

        self._write_index(vault, date_tag)
        self._write_leaderboard(vault, profiles)
        self._write_evolution(vault, evolution_log)
        self._write_strategy(vault, strategy_notes)
        self._write_dataview(vault)
        self._write_mindmap(vault, profiles)
        self._write_timeline(vault, evolution_log)

        zip_path = self.root / f"obsidian-vault-{date_tag}.zip"
        self._zip_dir(vault, zip_path)
        return ObsidianExport(vault_path=vault, zip_path=zip_path)

    def _write_index(self, vault: Path, date_tag: str) -> None:
        content = "\n".join(
            [
                f"# LegionForge Daily Vault {date_tag}",
                "",
                "- [[01_Prestige_Leaderboard]]",
                "- [[02_Evolution_Log]]",
                "- [[03_Strategy_Crucible]]",
                "- [[04_Dataview_Queries]]",
                "- [[05_Mind_Map]]",
                "- [[06_Timeline]]",
            ]
        )
        (vault / "00_Index.md").write_text(content, encoding="utf-8")

    def _write_leaderboard(self, vault: Path, profiles: list[PrestigeProfile]) -> None:
        rows = ["| Agent | Score | Level | Unlocks |", "|---|---:|---|---|"]
        for profile in sorted(profiles, key=lambda p: p.prestige_score, reverse=True):
            rows.append(
                f"| {profile.agent_id} | {profile.prestige_score:.1f} | {profile.level.value} | {', '.join(profile.unlocks)} |"
            )
        (vault / "01_Prestige_Leaderboard.md").write_text("\n".join(rows), encoding="utf-8")

    def _write_evolution(self, vault: Path, evolution_log: list[str]) -> None:
        lines = ["# Evolution Log", ""] + [f"- {line}" for line in evolution_log]
        (vault / "02_Evolution_Log.md").write_text("\n".join(lines), encoding="utf-8")

    def _write_strategy(self, vault: Path, strategy_notes: list[str]) -> None:
        lines = ["# Strategy Crucible", ""] + [f"- {line}" for line in strategy_notes]
        (vault / "03_Strategy_Crucible.md").write_text("\n".join(lines), encoding="utf-8")

    def _write_dataview(self, vault: Path) -> None:
        content = """# Dataview Queries

```dataview
TABLE prestige_score, prestige_level
FROM ""
WHERE file.name = "01_Prestige_Leaderboard"
SORT prestige_score DESC
```

```dataview
LIST
FROM ""
WHERE contains(file.name, "Evolution")
```
"""
        (vault / "04_Dataview_Queries.md").write_text(content, encoding="utf-8")

    def _write_mindmap(self, vault: Path, profiles: list[PrestigeProfile]) -> None:
        top = sorted(profiles, key=lambda p: p.prestige_score, reverse=True)[:8]
        lines = ["# Mind Map", "", "```mermaid", "mindmap", "  root((LegionForge))"]
        for profile in top:
            lines.append(f"    {profile.agent_id}(\"{profile.agent_id} :: {profile.level.value}\")")
        lines.append("```")
        (vault / "05_Mind_Map.md").write_text("\n".join(lines), encoding="utf-8")

    def _write_timeline(self, vault: Path, evolution_log: list[str]) -> None:
        lines = ["# Timeline", "", "```mermaid", "flowchart LR"]
        for idx, line in enumerate(evolution_log[:12]):
            lines.append(f"  S{idx}[\"{idx+1}. {line[:60]}\"]")
            if idx > 0:
                lines.append(f"  S{idx-1} --> S{idx}")
        lines.append("```")
        (vault / "06_Timeline.md").write_text("\n".join(lines), encoding="utf-8")

    @staticmethod
    def _zip_dir(source_dir: Path, out_zip: Path) -> None:
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in source_dir.rglob("*"):
                if path.is_file():
                    archive.write(path, arcname=path.relative_to(source_dir))


def write_obsidian_manifest(path: Path, export: ObsidianExport) -> None:
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "vault_path": str(export.vault_path),
        "zip_path": str(export.zip_path),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
