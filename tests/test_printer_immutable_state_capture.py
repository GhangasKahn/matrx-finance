from __future__ import annotations

from pathlib import Path

from legionforge.printer.immutable_state_capture import run_backup, verify_backup_hash


def test_run_backup_creates_archive_and_hash(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    klipper_dir = tmp_path / "klipper"
    out_dir = tmp_path / "backups"
    config_dir.mkdir(parents=True)
    klipper_dir.mkdir(parents=True)
    (config_dir / "printer.cfg").write_text("[printer]\nkinematics: cartesian\n", encoding="utf-8")
    (klipper_dir / "README.md").write_text("klipper source", encoding="utf-8")

    result = run_backup(sources=[config_dir, klipper_dir], output_dir=out_dir, prefix="test_backup")
    sidecar = result.archive_path.with_suffix(result.archive_path.suffix + ".sha256")

    assert result.archive_path.exists()
    assert sidecar.exists()
    assert result.verified
    assert verify_backup_hash(result.archive_path, result.sha256)


def test_verify_backup_hash_detects_tamper(tmp_path: Path) -> None:
    src_dir = tmp_path / "config"
    src_dir.mkdir()
    (src_dir / "a.cfg").write_text("x", encoding="utf-8")
    result = run_backup(sources=[src_dir], output_dir=tmp_path / "out", prefix="tamper_test")

    # Tamper archive and ensure verification fails.
    with result.archive_path.open("ab") as handle:
        handle.write(b"tamper")

    assert not verify_backup_hash(result.archive_path, result.sha256)
