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
