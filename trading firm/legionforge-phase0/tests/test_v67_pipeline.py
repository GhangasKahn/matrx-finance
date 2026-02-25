from pathlib import Path

from legionforge_phase0.v67_pipeline import run_v67_build


def test_v67_pipeline_emits_artifacts_and_manifests(tmp_path: Path) -> None:
    for folder in ["constitution", "manifests", "artifacts", "deploy"]:
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "constitution" / "LEGIONFORGE_CONSTITUTION.md").write_text(
        "# Constitution\nRule: legal only.\n",
        encoding="utf-8",
    )
    summary = run_v67_build(root=tmp_path, cycle=17)
    assert summary["version"] == "6.7"
    assert summary["phase2_warriors"] == 55
    assert summary["zero_trust_passed"] is True
    assert (tmp_path / "manifests" / "phase0_manifest.json").exists()
    assert (tmp_path / "manifests" / "phase8_manifest.json").exists()
    assert (tmp_path / "artifacts" / "v67" / "phase2" / "agent_naming_section.md").exists()
    assert (tmp_path / "artifacts" / "v67" / "phase8" / "zero_trust_protocol.json").exists()
