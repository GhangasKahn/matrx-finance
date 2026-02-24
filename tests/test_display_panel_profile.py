from __future__ import annotations

from legionforge.display.panel_profile import Neptune4ProPanelProfile


def test_panel_profile_resolves_known_binding() -> None:
    profile = Neptune4ProPanelProfile()
    binding = profile.resolve(page_id=19, component_id=4)
    assert binding is not None
    assert binding.action_id == "emergency_stop"
    assert binding.critical


def test_panel_profile_rows_are_non_empty() -> None:
    profile = Neptune4ProPanelProfile()
    rows = profile.as_rows()
    assert len(rows) >= 8
    assert any(row["action_id"] == "pause_resume_toggle" for row in rows)
