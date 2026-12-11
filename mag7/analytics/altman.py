"""Altman Z-Score model used by the NVIDIA dashboard.

The score is a pure function of the reported balance sheet and income
statement. Book equity and market capitalization are both accepted so the
dashboard can show the conservative and market-based variants.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AltmanInputs:
    total_assets: float | None
    total_liabilities: float | None
    current_assets: float | None
    current_liabilities: float | None
    retained_earnings: float | None
    ebit: float | None
    revenue: float | None


def altman_z(inputs: AltmanInputs, equity_value: float | None) -> float | None:
    """Return the Altman Z-Score, or ``None`` when a denominator is invalid."""
    values = (
        inputs.total_assets,
        inputs.total_liabilities,
        inputs.current_assets,
        inputs.current_liabilities,
        inputs.retained_earnings,
        inputs.ebit,
        inputs.revenue,
        equity_value,
    )
    if any(value is None for value in values):
        return None
    if inputs.total_assets == 0 or inputs.total_liabilities == 0:
        return None

    working_capital = inputs.current_assets - inputs.current_liabilities
    return (
        1.2 * (working_capital / inputs.total_assets)
        + 1.4 * (inputs.retained_earnings / inputs.total_assets)
        + 3.3 * (inputs.ebit / inputs.total_assets)
        + 0.6 * (equity_value / inputs.total_liabilities)
        + 1.0 * (inputs.revenue / inputs.total_assets)
    )
