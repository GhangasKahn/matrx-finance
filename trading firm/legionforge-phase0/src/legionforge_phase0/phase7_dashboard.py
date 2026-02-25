"""Phase 7: dashboard snapshot generation and Obsidian vault export index."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DashboardSnapshot:
    """Serializable snapshot used by the dashboard frontend."""

    generated_at_utc: str
    cycle: int
    leaderboard: list[tuple[str, int]]
    approved_trade_count: int
    total_tax_estimate: float
    hardening_pass_rate: float
    obsidian_notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def render_dashboard_html(snapshot: DashboardSnapshot) -> str:
    """Render a static dashboard page with transparent system state."""
    board_items = "\n".join(f"<li>{agent}: {score}</li>" for agent, score in snapshot.leaderboard)
    note_items = "\n".join(f"<li>{note}</li>" for note in snapshot.obsidian_notes)
    return (
        "<!doctype html>\n"
        "<html lang='en'>\n"
        "<head>\n"
        "  <meta charset='utf-8'/>\n"
        "  <meta name='viewport' content='width=device-width, initial-scale=1'/>\n"
        "  <title>LegionForge v6.7 Dashboard</title>\n"
        "  <style>\n"
        "    :root{--bg:#0f172a;--card:#111827;--text:#e5e7eb;--accent:#10b981;--warn:#f59e0b;}\n"
        "    body{margin:0;background:radial-gradient(circle at top,#1f2937,#020617);color:var(--text);font-family:'IBM Plex Sans',sans-serif;}\n"
        "    .wrap{max-width:980px;margin:24px auto;padding:0 16px;}\n"
        "    .card{background:var(--card);border:1px solid #1f2937;border-radius:12px;padding:16px;margin-bottom:12px;}\n"
        "    h1,h2{margin:0 0 8px 0;}\n"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        "  <div class='wrap'>\n"
        "    <h1>LegionForge v6.7 Dashboard</h1>\n"
        f"    <p>Cycle {snapshot.cycle} generated at {snapshot.generated_at_utc}</p>\n"
        "    <div class='card'><h2>Leaderboard</h2><ul>"
        f"{board_items}</ul></div>\n"
        "    <div class='card'><h2>Execution + Tax</h2>"
        f"<p>Approved trades: {snapshot.approved_trade_count}</p>"
        f"<p>Total NY tax estimate: {snapshot.total_tax_estimate:.2f}</p>"
        f"<p>Hardening pass rate: {snapshot.hardening_pass_rate:.2%}</p></div>\n"
        "    <div class='card'><h2>Obsidian Vault Notes</h2><ul>"
        f"{note_items}</ul></div>\n"
        "  </div>\n"
        "</body>\n"
        "</html>\n"
    )


def write_dashboard(output_dir: Path, snapshot: DashboardSnapshot) -> dict[str, Path]:
    """Write JSON + HTML dashboard files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "dashboard_snapshot.json"
    html_path = output_dir / "index.html"
    json_path.write_text(json.dumps(snapshot.to_dict(), indent=2), encoding="utf-8")
    html_path.write_text(render_dashboard_html(snapshot), encoding="utf-8")
    return {"json": json_path, "html": html_path}


def write_obsidian_index(output_dir: Path, notes: list[Path]) -> Path:
    """Write a small index for dashboard-to-Obsidian linking."""
    output_dir.mkdir(parents=True, exist_ok=True)
    index_path = output_dir / "obsidian_index.json"
    payload = {"notes": [str(path) for path in notes]}
    index_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return index_path


def query_obsidian_index(index_path: Path, query: str, max_results: int = 20) -> list[str]:
    """Search exported Obsidian index paths by substring query."""
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    notes = payload.get("notes", [])
    normalized = query.lower().strip()
    if not normalized:
        return notes[:max_results]
    matches = [note for note in notes if normalized in note.lower()]
    return matches[:max_results]


def write_query_interface(output_dir: Path, index_path: Path) -> Path:
    """Write small static query interface metadata for dashboard integrations."""
    interface_path = output_dir / "obsidian_query_interface.json"
    payload = {
        "index_path": str(index_path),
        "examples": [
            "AAPL",
            "Decision Traces",
            "Failure Autopsy",
            "Risk Ledger",
            "black-swan",
        ],
        "query_contract": {
            "input": "substring query over exported note paths",
            "output": "list of matching note paths",
        },
    }
    interface_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return interface_path
