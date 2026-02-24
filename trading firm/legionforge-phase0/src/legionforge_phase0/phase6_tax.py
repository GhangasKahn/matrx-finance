"""Phase 6: NY-specific tax estimates with daily attested export."""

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


class NYTaxLegion:
    """Compute simplified federal + NY tax burden."""

    def __init__(
        self,
        federal_short_rate: float = 0.32,
        federal_long_rate: float = 0.20,
        ny_state_rate: float = 0.0685,
        ny_city_rate: float = 0.0,
    ) -> None:
        self.federal_short_rate = federal_short_rate
        self.federal_long_rate = federal_long_rate
        self.ny_state_rate = ny_state_rate
        self.ny_city_rate = ny_city_rate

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


def attested_tax_update(secret_key: str, summary: TaxSummary, cycle: int) -> AttestationEnvelope:
    """Attach signed attestation to tax update payload."""
    payload = {
        "cycle": cycle,
        "summary": summary.to_dict(),
        "timestamp_utc": utc_now_iso(),
    }
    measurement = build_measurement(payload)
    return sign_measurement(
        secret_key=secret_key,
        measurement=measurement,
        nonce=f"tax-{cycle}",
        timestamp_utc=payload["timestamp_utc"],
    )


def render_tax_markdown(summary: TaxSummary, envelope: AttestationEnvelope) -> str:
    """Render tax note for Obsidian or dashboard display."""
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

