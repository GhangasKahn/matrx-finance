from legionforge_phase0.phase2_personality import (
    WARRIOR_NAMES,
    build_warrior_roster,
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
