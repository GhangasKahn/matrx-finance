from __future__ import annotations

from legionforge.v6.procurement import HardwareOrder, HardwareProcurementManager
from legionforge.v6.tax_legion import TaxInput, TaxLegionEngine


def test_tax_legion_simulation() -> None:
    engine = TaxLegionEngine()
    plan = engine.simulate(
        TaxInput(
            ordinary_income=250000,
            ordinary_expenses=40000,
            mark_to_market_gain=120000,
            qbi_eligible_income=80000,
        )
    )
    assert plan.net_after_tax > 0
    assert plan.qbi_deduction >= 0


def test_procurement_requires_key_auth() -> None:
    manager = HardwareProcurementManager()
    order = HardwareOrder(
        vendor="gpu-vendor",
        sku="RTX4090",
        quantity=1,
        max_unit_price=2000,
        destination_mailbox_provider="iPostal1",
    )
    assert not manager.place_order(order, key_authenticated=False)["ok"]
    assert manager.place_order(order, key_authenticated=True)["ok"]
