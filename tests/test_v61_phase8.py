from __future__ import annotations

from pathlib import Path


def test_v61_deploy_scripts_exist() -> None:
    assert Path("scripts/deploy_v61_macbook_to_5090.sh").exists()
    assert Path("scripts/run_v61_gates.sh").exists()
