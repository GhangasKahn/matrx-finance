from __future__ import annotations

from pathlib import Path


def test_v61_docs_and_directives_exist() -> None:
    assert Path("docs/v61_1/README_V61.md").exists()
    assert Path("docs/v61_1/SECURITY_PROOF_V61.md").exists()
    for i in range(9):
        assert Path(f"directives/v61_1/phase{i}.md").exists()
