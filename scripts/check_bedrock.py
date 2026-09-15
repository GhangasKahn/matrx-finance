"""Portable standard-library validation entrypoint for local editors and CI."""

import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
env = dict(os.environ, PYTHONPATH=str(root / "src"))
result = subprocess.run(
    [sys.executable, "-m", "unittest", "discover", "-s", "tests/bedrock", "-v"],
    cwd=root, env=env, check=False,
)
raise SystemExit(result.returncode)
