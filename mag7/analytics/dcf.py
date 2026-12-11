"""Discounted cash flow model used by the NVIDIA dashboard.

The model projects revenue and FCFF for ten years, adds a Gordon terminal
value, and divides by diluted shares after adding net cash. The reverse
solvers answer what terminal growth or WACC the current price implies.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence


DA_RATE = 0.015
CAPEX_RATE = 0.03
NWC_RATE = 0.12


@dataclass(frozen=True)
class DcfInputs:
    revenue: float
    tax_rate: float
    net_cash: float
    shares: float


@dataclass(frozen=True)
class DcfAssumptions:
    growth: Sequence[float]
    margins: Sequence[float]
    wacc: float
    terminal_growth: float

    def __post_init__(self) -> None:
        if len(self.growth) != len(self.margins):
            raise ValueError("growth and margins must have the same length")


DCF_SCENARIOS: dict[str, DcfAssumptions] = {
    "Bear": DcfAssumptions(
        growth=(0.15, 0.10, 0.08, 0.06, 0.04, 0.03, 0.025, 0.02, 0.02, 0.02),
        margins=(0.55, 0.52, 0.50, 0.48, 0.46, 0.45, 0.44, 0.43, 0.42, 0.42),
        wacc=0.145,
        terminal_growth=0.025,
    ),
    "Base": DcfAssumptions(
        growth=(0.18, 0.15, 0.12, 0.10, 0.08, 0.06, 0.05, 0.04, 0.035, 0.03),
        margins=(0.58, 0.56, 0.55, 0.54, 0.53, 0.52, 0.51, 0.50, 0.50, 0.50),
        wacc=0.138,
        terminal_growth=0.030,
    ),
    "Bull": DcfAssumptions(
        growth=(0.22, 0.20, 0.17, 0.14, 0.11, 0.08, 0.06, 0.05, 0.04, 0.03),
        margins=(0.60, 0.59, 0.58, 0.57, 0.56, 0.55, 0.54, 0.53, 0.52, 0.52),
        wacc=0.125,
        terminal_growth=0.035,
    ),
}


def dcf_per_share(inputs: DcfInputs, assumptions: DcfAssumptions) -> float | None:
    if inputs.shares <= 0:
        return None
    if assumptions.wacc <= assumptions.terminal_growth:
        return float("inf")

    revenue = inputs.revenue
    present_value = 0.0
    fcff = 0.0
    for year, (growth, margin) in enumerate(
        zip(assumptions.growth, assumptions.margins), 1
    ):
        prior_revenue = revenue
        revenue *= 1 + growth
        nopat = revenue * margin * (1 - inputs.tax_rate)
        depreciation = revenue * DA_RATE
        capex = revenue * CAPEX_RATE
        working_capital = (revenue - prior_revenue) * NWC_RATE
        fcff = nopat + depreciation - capex - working_capital
        present_value += fcff / (1 + assumptions.wacc) ** year

    terminal = (
        fcff
        * (1 + assumptions.terminal_growth)
        / (assumptions.wacc - assumptions.terminal_growth)
    )
    present_value += terminal / (1 + assumptions.wacc) ** len(assumptions.growth)
    return (present_value + inputs.net_cash) / inputs.shares


def implied_terminal_growth(
    target: float | None,
    inputs: DcfInputs,
    assumptions: DcfAssumptions,
) -> float | None:
    """Solve for the terminal growth rate implied by the target price per share.

    The return value is a percentage.
    """
    if target is None:
        return None
    low, high = 0.0, assumptions.wacc - 1e-4
    if high <= low:
        return None
    for _ in range(100):
        mid = (low + high) / 2
        value = dcf_per_share(inputs, replace(assumptions, terminal_growth=mid))
        if value is not None and value < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2 * 100


def implied_wacc(
    target: float | None,
    inputs: DcfInputs,
    assumptions: DcfAssumptions,
) -> float | None:
    """Solve for the WACC implied by ``target`` (in percent)."""
    if target is None:
        return None
    low, high = 0.03, 0.25
    for _ in range(80):
        mid = (low + high) / 2
        value = dcf_per_share(inputs, replace(assumptions, wacc=mid))
        if value is not None and value > target:
            low = mid
        else:
            high = mid
    return (low + high) / 2 * 100
