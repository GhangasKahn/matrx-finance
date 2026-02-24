from legionforge_phase0.prestige import GENESIS_PRESTIGE_GATE, PrestigeEvent, PrestigeLedger, should_run_genesis


def test_leaderboard_sorted_desc() -> None:
    ledger = PrestigeLedger()
    ledger.apply(PrestigeEvent(agent_id="a", delta=5, reason="win", cycle=0))
    ledger.apply(PrestigeEvent(agent_id="b", delta=10, reason="win", cycle=0))
    ledger.apply(PrestigeEvent(agent_id="a", delta=2, reason="bonus", cycle=0))

    board = ledger.leaderboard(limit=2)
    assert board == [("b", 10), ("a", 7)]


def test_genesis_gate() -> None:
    assert should_run_genesis(GENESIS_PRESTIGE_GATE + 1)
    assert not should_run_genesis(GENESIS_PRESTIGE_GATE)
