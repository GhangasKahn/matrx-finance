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
