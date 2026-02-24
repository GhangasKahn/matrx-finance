from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class FilingRecord:
    cik: str
    form: str
    filing_date: str
    accession: str


class EdgarSource:
    """EDGAR tools wrapper with graceful fallback across package variants."""

    def recent_filings(self, ticker: str, forms: tuple[str, ...] = ("10-K", "10-Q"), limit: int = 10) -> list[FilingRecord]:
        # Multiple packages exist; resolve dynamically to keep runtime deterministic.
        try:
            import edgar as _edgar  # type: ignore

            company = _edgar.Company(ticker)
            filings = company.get_filings(form=list(forms))
            out = []
            for filing in filings[:limit]:
                out.append(
                    FilingRecord(
                        cik=str(getattr(filing, "cik", "")),
                        form=str(getattr(filing, "form", "")),
                        filing_date=str(getattr(filing, "filing_date", "")),
                        accession=str(getattr(filing, "accession_number", "")),
                    )
                )
            return out
        except Exception:
            return []
