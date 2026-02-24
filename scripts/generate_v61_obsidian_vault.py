from __future__ import annotations

from pathlib import Path

from legionforge.v6.obsidian import ObsidianScribe, write_obsidian_manifest
from legionforge.v6.prestige import PrestigeProfile
from legionforge.v61.warriors import V61_WARRIORS


def main() -> None:
    root = Path("artifacts/v61_1")
    scribe = ObsidianScribe(root / "obsidian")
    profiles = [PrestigeProfile(agent_id=w.agent_id, prestige_score=8000 - i * 55) for i, w in enumerate(V61_WARRIORS[:30])]
    export = scribe.export_daily_vault(
        date_tag="20260224",
        profiles=profiles,
        evolution_log=[
            "Prestige council calibrated flagship tiers.",
            "Phalanx gate pack completed risk veto pass.",
            "Warrior prompt corpus refreshed from constitution lock.",
        ],
        strategy_notes=[
            "Volatility manifold edge candidate 01",
            "Cross-venue liquidity fracture probe",
            "Sentiment inversion campaign schedule",
        ],
    )
    write_obsidian_manifest(root / "obsidian_manifest.json", export)
    print({"vault": str(export.vault_path), "zip": str(export.zip_path)})


if __name__ == "__main__":
    main()
