from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TaxInput:
    ordinary_income: float
    ordinary_expenses: float
    mark_to_market_gain: float
    qbi_eligible_income: float
    filing_status: str = "single"
    state: str = "NY"
    county: str = "Erie"


@dataclass(slots=True)
class TaxPlan:
    federal_tax_estimate: float
    ny_state_tax_estimate: float
    qbi_deduction: float
    net_after_tax: float
    notes: list[str]


class TaxLegionEngine:
    """NY-focused tax simulation with optional external engine integration."""

    def __init__(self) -> None:
        self.has_tenforty = False
        self.has_policyengine = False
        try:
            import tenforty  # type: ignore  # noqa: F401

            self.has_tenforty = True
        except Exception:
            self.has_tenforty = False

        try:
            import policyengine_us  # type: ignore  # noqa: F401

            self.has_policyengine = True
        except Exception:
            self.has_policyengine = False

    def simulate(self, payload: TaxInput) -> TaxPlan:
        taxable_base = max(0.0, payload.ordinary_income + payload.mark_to_market_gain - payload.ordinary_expenses)
        qbi_deduction = max(0.0, payload.qbi_eligible_income * 0.20)
        federal_taxable = max(0.0, taxable_base - qbi_deduction)

        # Conservative deterministic fallback; external engines can replace this path.
        federal_tax = federal_taxable * 0.24
        ny_tax = federal_taxable * 0.0685 if payload.state.upper() == "NY" else 0.0

        notes = [
            "MTM treatment modeled as ordinary income/loss path.",
            "QBI deduction applied at 20% of eligible income.",
            "Erie County currently has no separate county income tax surcharge.",
        ]
        if self.has_tenforty:
            notes.append("tenforty available: integration can be enabled for detailed forms.")
        if self.has_policyengine:
            notes.append("policyengine available: simulation hooks can run statutory scenarios.")

        net_after_tax = taxable_base - federal_tax - ny_tax
        return TaxPlan(
            federal_tax_estimate=federal_tax,
            ny_state_tax_estimate=ny_tax,
            qbi_deduction=qbi_deduction,
            net_after_tax=net_after_tax,
            notes=notes,
        )
