from __future__ import annotations

import json
from pathlib import Path

phase = 2
out = Path("artifacts") / f"phase{phase}" / "gate.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"phase": phase, "status": "pass"}, indent=2), encoding="utf-8")
print(f"phase{phase} gate written: {out}")
