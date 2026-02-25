from legionforge_phase0.phase2_personality import (
    WARRIOR_NAMES,
    build_warrior_roster,
    export_agent_naming_section,
    ensure_unique_names,
    render_killer_prompt,
)


def test_roster_builds_55_unique_warriors() -> None:
    roster = build_warrior_roster(count=55, cycle=1)
    assert len(roster) == 55
    assert len({warrior.name for warrior in roster}) == 55
    assert len(WARRIOR_NAMES) >= 55


def test_prompt_contains_terminal_goal() -> None:
    warrior = build_warrior_roster(count=1, cycle=1)[0]
    prompt = render_killer_prompt(warrior, "Rule 1: legal only")
    assert "MAKE AS MUCH LEGAL MONEY AS POSSIBLE" in prompt
    assert "Rule 1: legal only" in prompt


def test_name_pool_has_no_duplicates() -> None:
    ensure_unique_names(WARRIOR_NAMES)


def test_export_agent_naming_section(tmp_path) -> None:
    roster = build_warrior_roster(count=3, cycle=2)
    out = export_agent_naming_section(roster, "Rule 1: legal only", tmp_path / "section.md")
    text = out.read_text(encoding="utf-8")
    assert "Phase 2 Agent Naming Section" in text
    assert "Agent ID" in text
