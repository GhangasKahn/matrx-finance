from __future__ import annotations

from pathlib import Path


def load_redacted_telemetry(path: Path) -> dict[str, object]:
    if not path.exists():
        return {"status": "booting"}
    return __import__("json").loads(path.read_text(encoding="utf-8"))
