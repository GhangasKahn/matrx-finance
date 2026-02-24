from legionforge_phase0.genesis import generate_batch, generate_unique_names, render_agent_prompt


CONSTITUTION = "Rule 1: legal operations only.\nRule 2: preserve capital."


def test_generate_55_unique_names() -> None:
    names = generate_unique_names(55)
    assert len(names) == 55
    assert len(set(names)) == 55


def test_batch_blocked_below_gate() -> None:
    profiles, events = generate_batch(
        generator_id="forge-lord",
        generator_prestige=3999,
        count=10,
        cycle=0,
    )
    assert profiles == []
    assert events == []


def test_render_prompt_contains_contract_and_constitution() -> None:
    profiles, _ = generate_batch(
        generator_id="forge-lord",
        generator_prestige=4500,
        count=1,
        cycle=0,
    )
    prompt = render_agent_prompt(profiles[0], CONSTITUTION)
    assert "Output contract" in prompt
    assert "Rule 1: legal operations only." in prompt
