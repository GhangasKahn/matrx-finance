from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  FIRMWARE OS :: ROLLBACK SNAPSHOTS
"""

import hashlib
import tarfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence


@dataclass(slots=True, frozen=True)
class SnapshotResult:
    archive_path: Path
    sha256: str
    verified: bool
    source_count: int


def _timestamp_utc() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_snapshot_hash(archive_path: Path, expected_sha256: str) -> bool:
    return _sha256_file(Path(archive_path)) == expected_sha256


def _validate_sources(sources: Sequence[Path]) -> list[Path]:
    resolved = sorted(Path(src).resolve() for src in sources)
    if not resolved:
        raise ValueError("at least one source path is required")
    for src in resolved:
        if not src.exists():
            raise FileNotFoundError(f"snapshot source path does not exist: {src}")
    return resolved


def _write_sidecar(archive_path: Path, digest: str) -> Path:
    sidecar = archive_path.with_suffix(archive_path.suffix + ".sha256")
    sidecar.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    return sidecar


def create_snapshot(
    sources: Sequence[Path],
    output_dir: Path,
    prefix: str = "omniforge_stack_snapshot",
) -> SnapshotResult:
    srcs = _validate_sources(sources)
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = out_dir / f"{prefix}_{_timestamp_utc()}.tar.gz"

    with tarfile.open(archive, "w:gz") as tar:
        for src in srcs:
            arcname = src.as_posix().lstrip("/")
            tar.add(src, arcname=arcname, recursive=True)

    digest = _sha256_file(archive)
    _write_sidecar(archive, digest)
    verified = verify_snapshot_hash(archive, digest)
    if not verified:
        raise RuntimeError(f"snapshot hash verification failed: {archive}")
    return SnapshotResult(
        archive_path=archive,
        sha256=digest,
        verified=True,
        source_count=len(srcs),
    )
