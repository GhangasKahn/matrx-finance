from pathlib import Path

from legionforge_phase0.v63_pipeline import run_v63_build


def test_v63_pipeline_emits_phase_manifests_and_artifacts(tmp_path: Path) -> None:
    for folder in ["constitution", "manifests", "artifacts", "deploy"]:
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "constitution" / "LEGIONFORGE_CONSTITUTION.md").write_text(
        "# Constitution\nRule: legal only.\n",
        encoding="utf-8",
    )
    summary = run_v63_build(root=tmp_path, cycle=7)
    assert summary["phase2_warriors"] == 55
    assert (tmp_path / "manifests" / "phase0_manifest.json").exists()
    assert (tmp_path / "manifests" / "phase8_manifest.json").exists()
    assert (tmp_path / "artifacts" / "v63" / "phase7" / "dashboard" / "index.html").exists()
