"""Small shared helpers for deterministic artifacts and timestamps."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp with explicit Z suffix."""
    return datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def file_sha256(path: Path) -> str:
    """Hash a file in a memory-safe streaming mode."""
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 64), b""):
            digest.update(chunk)
    return digest.hexdigest()
