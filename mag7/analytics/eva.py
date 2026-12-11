"""Economic Value Added (EVA) model used by the NVIDIA dashboard.

EVA uses invested capital net of cash and marketable securities, which is the
deliberate NVIDIA definition documented in ADR 0001. It is not the same as the
Mag7 comparison's gross-capital ROIC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from mag7.analytics.metrics import pct, safe_add, safe_sub


@dataclass(frozen=True)
class EvaInputs:
    ebit: Sequence[float | None]
    equity: Sequence[float | None]
    total_debt: Sequence[float | None]
    cash_and_securities: Sequence[float | None]
    market_value: Sequence[float | None]
    interest_expense: Sequence[float | None]
    average_debt: Sequence[float | None]
    cost_of_equity: float
    tax_rate: float = 0.21


@dataclass(frozen=True)
class EvaSeries:
    nopat: list[float | None]
    invested_capital: list[float | None]
    roic_net_capital: list[float | None]
    wacc: list[float | None]
    cost_of_debt: list[float | None]
    capital_charge: list[float | None]
    eva: list[float | None]
    spread: list[float | None]


def build_eva(inputs: EvaInputs) -> EvaSeries:
    """Build the per-year EVA series from normalized annual inputs."""
    nopat = [
        value * (1 - inputs.tax_rate) if value is not None else None
        for value in inputs.ebit
    ]
    invested_capital = [
        safe_sub(safe_add(equity, debt), cash)
        for equity, debt, cash in zip(
            inputs.equity, inputs.total_debt, inputs.cash_and_securities
        )
    ]
    roic = [pct(value, invested) for value, invested in zip(nopat, invested_capital)]

    wacc: list[float | None] = []
    cost_of_debt: list[float | None] = []
    for market_value, debt, interest, average_debt in zip(
        inputs.market_value,
        inputs.total_debt,
        inputs.interest_expense,
        inputs.average_debt,
    ):
        if (
            market_value is None
            or debt is None
            or interest is None
            or average_debt is None
        ):
            wacc.append(None)
            cost_of_debt.append(None)
            continue
        kd = interest / average_debt * (1 - inputs.tax_rate) if average_debt else 0.0
        cost_of_debt.append(kd * 100)
        capital = market_value + debt
        wacc.append(
            (
                (market_value / capital) * inputs.cost_of_equity
                + (debt / capital) * kd
            )
            * 100
            if capital
            else inputs.cost_of_equity * 100
        )

    capital_charge = [
        (rate / 100) * invested if rate is not None and invested is not None else None
        for rate, invested in zip(wacc, invested_capital)
    ]
    eva = [
        value - charge if value is not None and charge is not None else None
        for value, charge in zip(nopat, capital_charge)
    ]
    spread = [
        return_value - rate
        if return_value is not None and rate is not None
        else None
        for return_value, rate in zip(roic, wacc)
    ]
    return EvaSeries(
        nopat=nopat,
        invested_capital=invested_capital,
        roic_net_capital=roic,
        wacc=wacc,
        cost_of_debt=cost_of_debt,
        capital_charge=capital_charge,
        eva=eva,
        spread=spread,
    )
