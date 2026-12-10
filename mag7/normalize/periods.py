"""Generic fiscal-period helpers shared by company adapters."""

from __future__ import annotations

from datetime import date


def fiscal_year_label(end: str, fiscal_year_end_month: int) -> str:
    """Return ``FY2027`` for a period end, using the company's fiscal calendar."""
    d = date.fromisoformat(end)
    fiscal_year = d.year + (1 if d.month > fiscal_year_end_month else 0)
    return f"FY{fiscal_year}"


def quarter_number(end: str, fiscal_year_end_month: int) -> int:
    """Return 1..4 for the fiscal quarter that ends on ``end``."""
    d = date.fromisoformat(end)
    months_after_fye = (d.month - fiscal_year_end_month - 1) % 12
    return months_after_fye // 3 + 1


def quarter_label(end: str, fiscal_year_end_month: int) -> str:
    return f"Q{quarter_number(end, fiscal_year_end_month)} {fiscal_year_label(end, fiscal_year_end_month)}"


def compact_quarter_label(end: str, fiscal_year_end_month: int) -> str:
    """``Q3FY2027`` form used in cache filenames."""
    year = fiscal_year_label(end, fiscal_year_end_month)[2:]
    return f"Q{quarter_number(end, fiscal_year_end_month)}FY{year}"


def latest_10qs(submissions: dict, count: int = 4) -> list[dict]:
    """Latest ``count`` 10-Q filings, oldest first."""
    recent = submissions["filings"]["recent"]
    rows = []
    for i, form in enumerate(recent["form"]):
        if form != "10-Q":
            continue
        rows.append(
            {
                "form": form,
                "report": recent["reportDate"][i],
                "filed": recent["filingDate"][i],
                "accn": recent["accessionNumber"][i],
                "document": recent["primaryDocument"][i],
            }
        )
    rows.sort(key=lambda row: row["report"])
    return rows[-count:]
