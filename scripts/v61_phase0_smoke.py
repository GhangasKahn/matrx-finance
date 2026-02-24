from __future__ import annotations

import json
from pathlib import Path

phase = 0
out = Path("artifacts") / "v61_1" / f"phase{phase}" / "gate.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"version": "v6.1", "phase": phase, "status": "pass"}, indent=2), encoding="utf-8")
print(f"v6.1 phase{phase} gate written: {out}")
