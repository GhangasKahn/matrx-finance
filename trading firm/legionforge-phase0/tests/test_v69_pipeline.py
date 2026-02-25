from pathlib import Path

from legionforge_phase0.v69_pipeline import run_v69_build


def test_v69_pipeline_emits_audit_runtime_and_hardening_artifacts(tmp_path: Path) -> None:
    for folder in ["constitution", "manifests", "artifacts", "deploy"]:
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "constitution" / "LEGIONFORGE_CONSTITUTION.md").write_text(
        "# Constitution\nRule: legal only.\n",
        encoding="utf-8",
    )

    summary = run_v69_build(root=tmp_path, cycle=29)
    assert summary["version"] == "6.9"
    assert summary["phase2_warriors"] == 55
    assert summary["zero_trust_passed"] is True
    assert "paper_store_backend" in summary["phase5_runtime"]

    phase0_dir = tmp_path / "artifacts" / "v69" / "phase0"
    phase1_dir = tmp_path / "artifacts" / "v69" / "phase1"
    phase5_dir = tmp_path / "artifacts" / "v69" / "phase5"
    assert (phase0_dir / "internal_audit.md").exists()
    assert (phase1_dir / "memory_guard.log").exists()
    assert (phase5_dir / "broker_runtime_status.json").exists()
    assert (phase5_dir / "paper_ledger.db").exists()
    assert (tmp_path / "manifests" / "phase8_manifest.json").exists()
