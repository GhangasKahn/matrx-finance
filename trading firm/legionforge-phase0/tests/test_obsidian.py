from pathlib import Path

from legionforge_phase0.obsidian import DailyTelemetry, render_daily_markdown, write_daily_note
from legionforge_phase0.security import AttestationEnvelope


def test_render_and_write_daily_note(tmp_path: Path) -> None:
    telemetry = DailyTelemetry(
        date="2026-02-24",
        pnl_net=12.34,
        pnl_gross=23.45,
        drawdown=1.23,
        evolution_log=["Generated agents", "Updated manifest"],
    )
    envelope = AttestationEnvelope(
        measurement="abc",
        nonce="n1",
        timestamp_utc="2026-02-24T00:00:00Z",
        signature="sig",
    )

    md = render_daily_markdown(telemetry, envelope)
    assert "Net PnL: 12.34" in md
    assert "Measurement: `abc`" in md

    out = write_daily_note(tmp_path / "note.md", telemetry, envelope)
    assert out.exists()
    assert "Updated manifest" in out.read_text(encoding="utf-8")
