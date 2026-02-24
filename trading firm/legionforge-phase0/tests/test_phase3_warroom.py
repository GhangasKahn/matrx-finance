from legionforge_phase0.phase3_warroom import SpartanPhalanx, TradeIntent


def test_spartan_phalanx_approves_valid_trade() -> None:
    verdict = SpartanPhalanx().evaluate(
        TradeIntent(
            symbol="AAPL",
            venue="ibkr",
            side="BUY",
            quantity=5,
            expected_edge_bps=6,
            strategy_confidence=0.8,
            max_loss_usd=1000,
            jurisdiction="US",
            attested_runtime=True,
            policy_hash="a" * 64,
            liquidity_score=0.8,
        )
    )
    assert verdict.approved


def test_spartan_phalanx_blocks_bad_venue() -> None:
    verdict = SpartanPhalanx().evaluate(
        TradeIntent(
            symbol="AAPL",
            venue="unknown",
            side="BUY",
            quantity=5,
            expected_edge_bps=6,
            strategy_confidence=0.8,
            max_loss_usd=1000,
            jurisdiction="US",
            attested_runtime=True,
            policy_hash="a" * 64,
            liquidity_score=0.8,
        )
    )
    assert not verdict.approved
    assert "L2-Venue-Allowlist" in verdict.blocked_layers()
