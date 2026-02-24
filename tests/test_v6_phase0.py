from __future__ import annotations

from pathlib import Path

from legionforge.v6.constitution import BILL_OF_RIGHTS, CONSTITUTION_TEXT, constitution_block
from legionforge.v6.obsidian import ObsidianScribe
from legionforge.v6.prestige import PrestigeProfile


def test_constitution_assets_present() -> None:
    assert "LEGIONFORGE CONSTITUTION" in CONSTITUTION_TEXT
    assert "BILL OF RIGHTS FOR WARRIORS" in BILL_OF_RIGHTS
    block = constitution_block("score=2500", "vault=ready")
    assert "Prestige Context" in block
    assert "Obsidian Context" in block
    assert Path("src/legionforge/v6/prestige_schema.json").exists()


def test_obsidian_scribe_export(tmp_path: Path) -> None:
    scribe = ObsidianScribe(tmp_path)
    export = scribe.export_daily_vault(
        date_tag="20260224",
        profiles=[PrestigeProfile(agent_id="forge_lord", prestige_score=4200)],
        evolution_log=["edge hardened"],
        strategy_notes=["new volatility manifold"],
    )
    assert export.vault_path.exists()
    assert export.zip_path.exists()
