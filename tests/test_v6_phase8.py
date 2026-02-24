from __future__ import annotations

from pathlib import Path


def test_v6_deploy_scripts_exist() -> None:
    assert Path("scripts/deploy_v6_macbook_to_4090.sh").exists()
    assert Path("scripts/deploy_v6_hetzner_oracle.sh").exists()


def test_v6_directives_exist() -> None:
    for i in range(9):
        assert Path(f"directives/v6/phase{i}.md").exists()
