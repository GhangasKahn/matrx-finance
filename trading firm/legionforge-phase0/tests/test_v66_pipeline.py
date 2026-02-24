from pathlib import Path

from legionforge_phase0.v66_pipeline import run_v66_build


def test_v66_pipeline_emits_artifacts_and_manifests(tmp_path: Path) -> None:
    for folder in ["constitution", "manifests", "artifacts", "deploy"]:
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "constitution" / "LEGIONFORGE_CONSTITUTION.md").write_text(
        "# Constitution\nRule: legal only.\n",
        encoding="utf-8",
    )
    summary = run_v66_build(root=tmp_path, cycle=13)
    assert summary["version"] == "6.6"
    assert summary["phase2_warriors"] == 55
    assert "phase1_memory_usage_gb" in summary
    assert summary["zero_trust_passed"] is True
    assert (tmp_path / "manifests" / "phase0_manifest.json").exists()
    assert (tmp_path / "manifests" / "phase8_manifest.json").exists()
    assert (tmp_path / "artifacts" / "v66" / "phase1" / "m1_8gb_profile.json").exists()
    assert (tmp_path / "artifacts" / "v66" / "phase1" / "memory_guard.json").exists()
    assert (tmp_path / "artifacts" / "v66" / "phase2" / "agent_naming_section.md").exists()
    assert (tmp_path / "artifacts" / "v66" / "phase8" / "zero_trust_protocol.json").exists()
