"""Phase 6: NY-specific tax estimates, §475 MTM simulation, and draft filing exports."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .security import AttestationEnvelope, build_measurement, sign_measurement
from .utils import utc_now_iso


@dataclass(frozen=True)
class TaxLot:
    """Closed position lot used for tax estimation."""

    symbol: str
    proceeds_usd: float
    cost_basis_usd: float
    holding_days: int


@dataclass(frozen=True)
class TaxSummary:
    """Daily tax snapshot for federal and NY obligations."""

    short_term_gain: float
    long_term_gain: float
    federal_tax: float
    ny_state_tax: float
    ny_city_tax: float
    total_tax: float

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True)
class TTSEligibility:
    """Trader Tax Status qualification snapshot used by MTM simulation."""

    qualified: bool
    trading_days: int
    avg_holding_days: float
    trades_per_day: float
    rationale: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class QuarterlyEstimate:
    """Quarterly estimate schedule entry."""

    quarter: str
    due_date: str
    federal_due: float
    ny_state_due: float
    ny_city_due: float
    total_due: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class DraftReturnPackage:
    """Draft return skeleton for 1040/1065 planning workflows."""

    form_1040_summary: dict[str, float]
    form_1065_summary: dict[str, float]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class MtmSimulation:
    """NY §475 mark-to-market simulation output."""

    elected_475_mtm: bool
    tts: TTSEligibility
    net_trading_income: float
    qbi_deduction: float
    taxable_income_after_qbi: float
    federal_tax: float
    ny_state_tax: float
    ny_city_tax: float
    total_tax: float
    quarterly_estimates: list[QuarterlyEstimate]
    draft_returns: DraftReturnPackage

    def to_dict(self) -> dict[str, object]:
        return {
            "elected_475_mtm": self.elected_475_mtm,
            "tts": self.tts.to_dict(),
            "net_trading_income": self.net_trading_income,
            "qbi_deduction": self.qbi_deduction,
            "taxable_income_after_qbi": self.taxable_income_after_qbi,
            "federal_tax": self.federal_tax,
            "ny_state_tax": self.ny_state_tax,
            "ny_city_tax": self.ny_city_tax,
            "total_tax": self.total_tax,
            "quarterly_estimates": [entry.to_dict() for entry in self.quarterly_estimates],
            "draft_returns": self.draft_returns.to_dict(),
        }


class NYTaxLegion:
    """Compute federal + NY burden and MTM planning projections."""

    def __init__(
        self,
        federal_short_rate: float = 0.32,
        federal_long_rate: float = 0.20,
        ny_state_rate: float = 0.0685,
        ny_city_rate: float = 0.0,
        qbi_rate: float = 0.20,
    ) -> None:
        self.federal_short_rate = federal_short_rate
        self.federal_long_rate = federal_long_rate
        self.ny_state_rate = ny_state_rate
        self.ny_city_rate = ny_city_rate
        self.qbi_rate = qbi_rate

    def estimate(self, lots: list[TaxLot]) -> TaxSummary:
        short_term = 0.0
        long_term = 0.0
        for lot in lots:
            gain = lot.proceeds_usd - lot.cost_basis_usd
            if lot.holding_days < 365:
                short_term += gain
            else:
                long_term += gain

        taxable_short = max(0.0, short_term)
        taxable_long = max(0.0, long_term)
        federal = (taxable_short * self.federal_short_rate) + (taxable_long * self.federal_long_rate)
        ny_state = (taxable_short + taxable_long) * self.ny_state_rate
        ny_city = (taxable_short + taxable_long) * self.ny_city_rate
        total = federal + ny_state + ny_city
        return TaxSummary(
            short_term_gain=round(short_term, 2),
            long_term_gain=round(long_term, 2),
            federal_tax=round(federal, 2),
            ny_state_tax=round(ny_state, 2),
            ny_city_tax=round(ny_city, 2),
            total_tax=round(total, 2),
        )

    @staticmethod
    def evaluate_tts(trading_days: int, avg_holding_days: float, trades_per_day: float) -> TTSEligibility:
        """Evaluate Trader Tax Status using simple deterministic heuristics."""
        qualified = trading_days >= 180 and avg_holding_days <= 31 and trades_per_day >= 3.0
        rationale_parts: list[str] = []
        rationale_parts.append("trading_days>=180" if trading_days >= 180 else "trading_days<180")
        rationale_parts.append("avg_holding_days<=31" if avg_holding_days <= 31 else "avg_holding_days>31")
        rationale_parts.append("trades_per_day>=3" if trades_per_day >= 3.0 else "trades_per_day<3")
        return TTSEligibility(
            qualified=qualified,
            trading_days=trading_days,
            avg_holding_days=round(avg_holding_days, 2),
            trades_per_day=round(trades_per_day, 2),
            rationale=", ".join(rationale_parts),
        )

    def estimate_mtm(
        self,
        lots: list[TaxLot],
        unrealized_mtm_pnl: float,
        *,
        tts: TTSEligibility,
        elected_475_mtm: bool,
    ) -> MtmSimulation:
        """Compute §475 MTM simulation and draft filing outputs."""
        base = self.estimate(lots)
        if elected_475_mtm and tts.qualified:
            net_trading_income = base.short_term_gain + base.long_term_gain + unrealized_mtm_pnl
            # Under MTM we model all gain as ordinary for this simulation.
            ordinary_income = max(0.0, net_trading_income)
            qbi_deduction = max(0.0, ordinary_income * self.qbi_rate)
            taxable_income = max(0.0, ordinary_income - qbi_deduction)
            federal_tax = taxable_income * self.federal_short_rate
            ny_state_tax = taxable_income * self.ny_state_rate
            ny_city_tax = taxable_income * self.ny_city_rate
        else:
            net_trading_income = base.short_term_gain + base.long_term_gain
            qbi_deduction = 0.0
            taxable_income = max(0.0, net_trading_income)
            federal_tax = base.federal_tax
            ny_state_tax = base.ny_state_tax
            ny_city_tax = base.ny_city_tax

        total_tax = federal_tax + ny_state_tax + ny_city_tax
        quarterly = self._quarterly_schedule(federal_tax=federal_tax, ny_state_tax=ny_state_tax, ny_city_tax=ny_city_tax)
        draft_returns = DraftReturnPackage(
            form_1040_summary={
                "schedule_c_income": round(net_trading_income, 2),
                "qbi_deduction": round(qbi_deduction, 2),
                "taxable_income": round(taxable_income, 2),
                "estimated_federal_tax": round(federal_tax, 2),
            },
            form_1065_summary={
                "ordinary_business_income": round(net_trading_income, 2),
                "section_475_mtm_elected": 1.0 if elected_475_mtm else 0.0,
                "qbi_amount": round(max(0.0, net_trading_income - qbi_deduction), 2),
            },
        )

        return MtmSimulation(
            elected_475_mtm=elected_475_mtm,
            tts=tts,
            net_trading_income=round(net_trading_income, 2),
            qbi_deduction=round(qbi_deduction, 2),
            taxable_income_after_qbi=round(taxable_income, 2),
            federal_tax=round(federal_tax, 2),
            ny_state_tax=round(ny_state_tax, 2),
            ny_city_tax=round(ny_city_tax, 2),
            total_tax=round(total_tax, 2),
            quarterly_estimates=quarterly,
            draft_returns=draft_returns,
        )

    @staticmethod
    def _quarterly_schedule(federal_tax: float, ny_state_tax: float, ny_city_tax: float) -> list[QuarterlyEstimate]:
        due_dates = [
            ("Q1", "2026-04-15"),
            ("Q2", "2026-06-15"),
            ("Q3", "2026-09-15"),
            ("Q4", "2027-01-15"),
        ]
        schedule: list[QuarterlyEstimate] = []
        for quarter, due in due_dates:
            federal_due = federal_tax / 4.0
            ny_state_due = ny_state_tax / 4.0
            ny_city_due = ny_city_tax / 4.0
            schedule.append(
                QuarterlyEstimate(
                    quarter=quarter,
                    due_date=due,
                    federal_due=round(federal_due, 2),
                    ny_state_due=round(ny_state_due, 2),
                    ny_city_due=round(ny_city_due, 2),
                    total_due=round(federal_due + ny_state_due + ny_city_due, 2),
                )
            )
        return schedule


def attested_tax_update(secret_key: str, summary: TaxSummary | MtmSimulation, cycle: int) -> AttestationEnvelope:
    """Attach signed attestation to tax update payload."""
    payload = {
        "cycle": cycle,
        "summary": summary.to_dict() if hasattr(summary, "to_dict") else asdict(summary),
        "timestamp_utc": utc_now_iso(),
    }
    measurement = build_measurement(payload)
    return sign_measurement(
        secret_key=secret_key,
        measurement=measurement,
        nonce=f"tax-{cycle}",
        timestamp_utc=payload["timestamp_utc"],
    )


def render_tax_markdown(summary: TaxSummary | MtmSimulation, envelope: AttestationEnvelope) -> str:
    """Render tax note for Obsidian or dashboard display."""
    if isinstance(summary, MtmSimulation):
        quarters = "\n".join(
            f"- {entry.quarter} due {entry.due_date}: {entry.total_due:.2f}"
            for entry in summary.quarterly_estimates
        )
        return (
            "# Tax Legion Daily Update\n\n"
            f"- Section 475 MTM elected: {summary.elected_475_mtm}\n"
            f"- TTS qualified: {summary.tts.qualified} ({summary.tts.rationale})\n"
            f"- Net trading income: {summary.net_trading_income:.2f}\n"
            f"- QBI deduction (20%): {summary.qbi_deduction:.2f}\n"
            f"- Taxable income after QBI: {summary.taxable_income_after_qbi:.2f}\n"
            f"- Federal estimate: {summary.federal_tax:.2f}\n"
            f"- NY State estimate: {summary.ny_state_tax:.2f}\n"
            f"- NY City estimate: {summary.ny_city_tax:.2f}\n"
            f"- Total estimated tax: {summary.total_tax:.2f}\n\n"
            "## Quarterly Estimates\n"
            f"{quarters}\n\n"
            "## Draft Return Stubs\n"
            f"- Form 1040 fields: `{summary.draft_returns.form_1040_summary}`\n"
            f"- Form 1065 fields: `{summary.draft_returns.form_1065_summary}`\n\n"
            "## Attestation\n"
            f"- Measurement: `{envelope.measurement}`\n"
            f"- Timestamp: `{envelope.timestamp_utc}`\n"
            f"- Signature: `{envelope.signature}`\n"
        )

    return (
        "# Tax Legion Daily Update\n\n"
        f"- Short-term gain: {summary.short_term_gain:.2f}\n"
        f"- Long-term gain: {summary.long_term_gain:.2f}\n"
        f"- Federal estimate: {summary.federal_tax:.2f}\n"
        f"- NY State estimate: {summary.ny_state_tax:.2f}\n"
        f"- NY City estimate: {summary.ny_city_tax:.2f}\n"
        f"- Total estimated tax: {summary.total_tax:.2f}\n\n"
        "## Attestation\n"
        f"- Measurement: `{envelope.measurement}`\n"
        f"- Timestamp: `{envelope.timestamp_utc}`\n"
        f"- Signature: `{envelope.signature}`\n"
    )
