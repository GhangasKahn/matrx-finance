from legionforge_phase0.phase6_tax import NYTaxLegion, TaxLot, attested_tax_update
from legionforge_phase0.security import verify_envelope


def test_ny_tax_estimate_and_attestation() -> None:
    summary = NYTaxLegion(ny_city_rate=0.0).estimate(
        [
            TaxLot("AAPL", 12000, 10000, 90),
            TaxLot("BTC-USD", 10000, 9000, 400),
        ]
    )
    envelope = attested_tax_update("k", summary, cycle=1)
    assert summary.total_tax > 0
    assert verify_envelope("k", envelope)


def test_mtm_simulation_and_qbi_schedule() -> None:
    legion = NYTaxLegion(ny_city_rate=0.0)
    tts = legion.evaluate_tts(trading_days=220, avg_holding_days=9.5, trades_per_day=4.2)
    mtm = legion.estimate_mtm(
        [
            TaxLot("AAPL", 12000, 10000, 90),
            TaxLot("BTC-USD", 10000, 9000, 400),
        ],
        unrealized_mtm_pnl=800.0,
        tts=tts,
        elected_475_mtm=True,
    )
    assert mtm.tts.qualified is True
    assert mtm.qbi_deduction >= 0
    assert len(mtm.quarterly_estimates) == 4
    assert mtm.total_tax >= 0
