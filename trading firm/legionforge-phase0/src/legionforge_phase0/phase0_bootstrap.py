"""End-to-end Phase 0 bootstrap that materializes artifacts and a manifest."""

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from .genesis import generate_batch, render_agent_prompt, to_legion_core_payload
from .obsidian import DailyTelemetry, write_daily_note, write_obsidian_vault
from .prestige import PrestigeLedger
from .security import build_measurement, sign_measurement, verify_envelope
from .utils import file_sha256, utc_now_iso


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _read_constitution_excerpt(path: Path, max_lines: int = 14) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[:max_lines])


def main() -> None:
    root = _project_root()
    output_root = root / "artifacts" / "phase0"
    prompts_dir = output_root / "prompts"
    output_root.mkdir(parents=True, exist_ok=True)
    prompts_dir.mkdir(parents=True, exist_ok=True)

    constitution_path = root / "constitution" / "LEGIONFORGE_CONSTITUTION.md"
    constitution_excerpt = _read_constitution_excerpt(constitution_path)

    profiles, penalty_events = generate_batch(
        generator_id="forge-lord",
        generator_prestige=4500,
        count=55,
        cycle=0,
    )

    ledger = PrestigeLedger()
    ledger.apply_many(penalty_events)

    legion_core_payload = to_legion_core_payload(profiles)
    legion_core_path = output_root / "legion_core.json"
    legion_core_path.write_text(json.dumps(legion_core_payload, indent=2), encoding="utf-8")

    for profile in profiles:
        prompt_text = render_agent_prompt(profile, constitution_excerpt)
        prompt_path = prompts_dir / f"{profile.agent_id}.md"
        prompt_path.write_text(prompt_text, encoding="utf-8")

    telemetry_payload = {
        "artifact": "daily_observer_report",
        "legion_core_sha256": file_sha256(legion_core_path),
        "generated_agents": len(profiles),
        "penalties": len(penalty_events),
    }
    measurement = build_measurement(telemetry_payload)

    attestation_secret = os.environ.get("LEGIONFORGE_ATTEST_KEY", "local-dev-attest-key")
    envelope = sign_measurement(
        secret_key=attestation_secret,
        measurement=measurement,
        nonce=uuid4().hex,
        timestamp_utc=utc_now_iso(),
    )
    if not verify_envelope(attestation_secret, envelope):
        raise RuntimeError("Attestation self-check failed")

    telemetry = DailyTelemetry(
        date=envelope.timestamp_utc[:10],
        pnl_net=0.0,
        pnl_gross=0.0,
        drawdown=0.0,
        evolution_log=[
            f"Generated {len(profiles)} phase-0 genesis agents",
            f"Applied {len(penalty_events)} genesis penalties",
            "Exported prompts and legion_core payload",
        ],
    )

    note_path = write_daily_note(output_root / "obsidian_daily_report.md", telemetry=telemetry, envelope=envelope)
    vault_notes = write_obsidian_vault(
        output_root / "obsidian_vault",
        date=telemetry.date,
        key_topics=["Strategy Board", "Failure Autopsy", "Risk Ledger", "Execution Review", "Research Queue"],
        daily_note=note_path.read_text(encoding="utf-8"),
    )

    manifest = {
        "phase": 0,
        "generated_at_utc": envelope.timestamp_utc,
        "artifacts": [
            {"path": str(legion_core_path.relative_to(root)), "sha256": file_sha256(legion_core_path)},
            {"path": str(note_path.relative_to(root)), "sha256": file_sha256(note_path)},
            *[
                {"path": str(path.relative_to(root)), "sha256": file_sha256(path)}
                for path in vault_notes
            ],
        ],
        "counts": {
            "agents": len(profiles),
            "prompts": len(list(prompts_dir.glob("*.md"))),
            "penalty_events": len(penalty_events),
        },
        "attestation": envelope.to_dict(),
        "prestige_snapshot": ledger.snapshot(cycle=0),
    }

    manifest_path = root / "manifests" / "phase0_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"[phase0] wrote {legion_core_path}")
    print(f"[phase0] wrote {note_path}")
    print(f"[phase0] updated {manifest_path}")


if __name__ == "__main__":
    main()
