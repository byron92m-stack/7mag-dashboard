"""Third-party market metrics shown alongside the SEC-reported figures.

Forward P/E, historical P/E medians and YTD returns use market data, not SEC
XBRL. They are kept in a separate module and payload so the provenance is
explicit.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class PePoint:
    fy: str
    fiscal_year_end: str
    price_date: str | None
    close: float | None
    eps: float | None
    pe: float | None


def forward_pe(price: float | None, forward_eps: float | None) -> float | None:
    """Return price / consensus forward EPS, or ``None`` when EPS is non-positive."""
    if price is None or forward_eps is None or forward_eps <= 0:
        return None
    return price / forward_eps


def pe_median(points: Sequence[PePoint]) -> tuple[float | None, int]:
    """Return the median of positive historical P/E values and the years used."""
    values = [
        point.pe
        for point in points
        if point.pe is not None and point.pe > 0
    ]
    if not values:
        return None, 0
    return statistics.median(values), len(values)


def ytd_return(
    current_price: float | None, prior_year_end_close: float | None
) -> float | None:
    """Return the calendar-year price return in percent."""
    if current_price is None or prior_year_end_close in (None, 0):
        return None
    return (current_price / prior_year_end_close - 1) * 100
