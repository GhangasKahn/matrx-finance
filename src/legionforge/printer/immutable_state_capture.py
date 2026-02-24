from __future__ import annotations

import argparse
import hashlib
import tarfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence


@dataclass(slots=True, frozen=True)
class BackupResult:
    archive_path: Path
    sha256: str
    verified: bool


def utc_timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _validate_sources(sources: Sequence[Path]) -> list[Path]:
    srcs = [Path(s).resolve() for s in sources]
    if len(srcs) < 1:
        raise ValueError("at least one source path is required")
    for src in srcs:
        if not src.exists():
            raise FileNotFoundError(f"source path does not exist: {src}")
    return srcs


def create_backup_archive(
    sources: Sequence[Path],
    output_dir: Path,
    prefix: str = "omniforge_cold_storage",
) -> Path:
    srcs = _validate_sources(sources)
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{prefix}_{utc_timestamp()}.tar.gz"

    with tarfile.open(archive_path, "w:gz") as tar:
        for src in sorted(srcs, key=lambda p: str(p)):
            # Preserve a stable top-level folder name per source for deterministic recovery.
            tar.add(src, arcname=src.name, recursive=True)
    return archive_path


def write_hash_sidecar(archive_path: Path, digest: str) -> Path:
    sidecar = archive_path.with_suffix(archive_path.suffix + ".sha256")
    sidecar.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    return sidecar


def verify_backup_hash(archive_path: Path, expected_sha256: str) -> bool:
    actual = file_sha256(archive_path)
    return actual == expected_sha256


def run_backup(sources: Sequence[Path], output_dir: Path, prefix: str = "omniforge_cold_storage") -> BackupResult:
    archive = create_backup_archive(sources=sources, output_dir=output_dir, prefix=prefix)
    digest = file_sha256(archive)
    write_hash_sidecar(archive, digest)
    verified = verify_backup_hash(archive, digest)
    if not verified:
        raise RuntimeError(f"archive hash verification failed: {archive}")
    return BackupResult(archive_path=archive, sha256=digest, verified=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create immutable cold-storage backup archive for OpenNept4une/Klipper state."
    )
    parser.add_argument(
        "--source",
        action="append",
        dest="sources",
        default=[],
        help="source directory to include (repeatable).",
    )
    parser.add_argument(
        "--output-dir",
        default="/home/mks/printer_data/backups/omniforge",
        help="directory where archive and hash sidecar are written.",
    )
    parser.add_argument(
        "--prefix",
        default="omniforge_cold_storage",
        help="archive filename prefix.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    sources = args.sources or ["/home/mks/printer_data/config", "/home/mks/klipper"]
    result = run_backup(
        sources=[Path(s) for s in sources],
        output_dir=Path(args.output_dir),
        prefix=args.prefix,
    )
    print(f"archive={result.archive_path}")
    print(f"sha256={result.sha256}")
    print(f"verified={result.verified}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
