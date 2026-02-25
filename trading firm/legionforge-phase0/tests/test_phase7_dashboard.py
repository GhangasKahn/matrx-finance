from pathlib import Path

from legionforge_phase0.phase7_dashboard import (
    DashboardSnapshot,
    query_obsidian_index,
    write_dashboard,
    write_obsidian_index,
    write_query_interface,
)


def test_dashboard_writes_json_html_and_obsidian_index(tmp_path: Path) -> None:
    snapshot = DashboardSnapshot(
        generated_at_utc="2026-02-24T00:00:00Z",
        cycle=1,
        leaderboard=[("agent-a", 10)],
        approved_trade_count=2,
        total_tax_estimate=1234.5,
        hardening_pass_rate=0.9,
        obsidian_notes=["a.md", "b.md"],
    )
    files = write_dashboard(tmp_path / "dash", snapshot)
    index = write_obsidian_index(tmp_path / "dash", [tmp_path / "a.md", tmp_path / "b.md"])
    assert files["json"].exists()
    assert files["html"].exists()
    assert index.exists()
    interface = write_query_interface(tmp_path / "dash", index)
    assert interface.exists()
    assert query_obsidian_index(index, "a.md") == [str(tmp_path / "a.md")]
