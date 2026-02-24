"""Obsidian markdown export for daily attested telemetry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .security import AttestationEnvelope


@dataclass(frozen=True)
class DailyTelemetry:
    """Minimal daily telemetry block exposed to read-only observer."""

    date: str
    pnl_net: float
    pnl_gross: float
    drawdown: float
    evolution_log: list[str]


def render_daily_markdown(telemetry: DailyTelemetry, envelope: AttestationEnvelope) -> str:
    """Generate the markdown document for Obsidian ingestion."""
    evolution = "\n".join(f"- {entry}" for entry in telemetry.evolution_log)
    return (
        f"# {telemetry.date} LegionForge Daily Report\n\n"
        "## PnL\n"
        f"- Net PnL: {telemetry.pnl_net:.2f}\n"
        f"- Gross PnL: {telemetry.pnl_gross:.2f}\n"
        f"- Drawdown: {telemetry.drawdown:.2f}\n\n"
        "## Evolution Log\n"
        f"{evolution}\n\n"
        "## Attestation\n"
        f"- Measurement: `{envelope.measurement}`\n"
        f"- Nonce: `{envelope.nonce}`\n"
        f"- Timestamp UTC: `{envelope.timestamp_utc}`\n"
        f"- Signature: `{envelope.signature}`\n"
    )


def write_daily_note(path: Path, telemetry: DailyTelemetry, envelope: AttestationEnvelope) -> Path:
    """Write markdown output and return created path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_daily_markdown(telemetry, envelope), encoding="utf-8")
    return path


def build_mermaid_map(date: str, key_topics: list[str]) -> str:
    """Create a deterministic Mermaid mind map used in Obsidian graph workflows."""
    nodes = "\n".join(
        f'    topic_{idx}["{topic}"] --> objective["Legal Profit Objective"]'
        for idx, topic in enumerate(key_topics, start=1)
    )
    return (
        "```mermaid\n"
        "flowchart LR\n"
        '    daily["Daily Vault ' + date + '"] --> objective["Legal Profit Objective"]\n'
        f"{nodes}\n"
        "```\n"
    )


def render_knowledge_hub(date: str, key_topics: list[str]) -> str:
    """Render an Obsidian note with Dataview query and bidirectional links."""
    topic_links = "\n".join(f"- [[{date}/{topic}]]" for topic in key_topics)
    return (
        f"# {date} Knowledge Hub\n\n"
        "## Strategy Graph\n"
        f"{build_mermaid_map(date, key_topics)}\n"
        "## Bidirectional Links\n"
        f"{topic_links}\n\n"
        "## Dataview\n"
        "```dataview\n"
        "TABLE file.ctime as Created, file.mtime as Updated\n"
        f'FROM "{date}"\n'
        "SORT file.mtime DESC\n"
        "```\n"
    )


def write_obsidian_vault(vault_root: Path, date: str, key_topics: list[str], daily_note: str) -> list[Path]:
    """Write a full daily Obsidian vault slice with strategy graph and links."""
    day_dir = vault_root / date
    day_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    daily_path = day_dir / "Daily Report.md"
    daily_path.write_text(daily_note, encoding="utf-8")
    written.append(daily_path)

    hub_path = day_dir / "Knowledge Hub.md"
    hub_path.write_text(render_knowledge_hub(date=date, key_topics=key_topics), encoding="utf-8")
    written.append(hub_path)

    for topic in key_topics:
        topic_path = day_dir / f"{topic}.md"
        topic_path.write_text(
            (
                f"# {topic}\n\n"
                f"Parent: [[{date}/Knowledge Hub]]\n"
                "Status: active\n"
            ),
            encoding="utf-8",
        )
        written.append(topic_path)

    return written
