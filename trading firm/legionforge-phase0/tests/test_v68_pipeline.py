from pathlib import Path

from legionforge_phase0.v68_pipeline import run_v68_build


def test_v68_pipeline_emits_runtime_status_and_ledger(tmp_path: Path) -> None:
    for folder in ["constitution", "manifests", "artifacts", "deploy"]:
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "constitution" / "LEGIONFORGE_CONSTITUTION.md").write_text(
        "# Constitution\nRule: legal only.\n",
        encoding="utf-8",
    )

    summary = run_v68_build(root=tmp_path, cycle=23)
    assert summary["version"] == "6.8"
    assert summary["phase2_warriors"] == 55
    assert "phase5_runtime" in summary
    assert summary["zero_trust_passed"] is True

    phase5_dir = tmp_path / "artifacts" / "v68" / "phase5"
    assert (phase5_dir / "execution.json").exists()
    assert (phase5_dir / "broker_runtime_status.json").exists()
    assert (phase5_dir / "paper_ledger.db").exists()
    assert (tmp_path / "manifests" / "phase8_manifest.json").exists()
