"""Canonical derived metrics shared by dashboards and the Mag7 comparison.

Pure functions only: no filesystem, no SEC client and no renderer imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from mag7.analytics.metrics import pct, safe_div

TAX_RATE = 0.21


@dataclass(frozen=True)
class TTMValue:
    value: float | None
    basis: str
    annual_end: str
    quarter_end: str | None
    fallback: bool = False


def last_value(value):
    """Return the last non-None value of a series (or the scalar itself)."""
    if isinstance(value, (list, tuple)):
        for item in reversed(value):
            if item is not None:
                return item
        return None
    return value


def latest_shares(
    annual_shares: float | None,
    quarter_shares: float | None,
    annual_end: str,
    quarter_end: str | None,
) -> float | None:
    """Use the latest reported diluted count: 10-Q if newer, otherwise 10-K."""
    if quarter_shares is not None and quarter_shares > 0 and quarter_end and annual_end < quarter_end:
        return quarter_shares
    return annual_shares


def ttm_value(
    annual: float | None,
    current_ytd: float | None,
    prior_ytd: float | None,
    annual_end: str,
    quarter_end: str | None,
) -> TTMValue:
    """Apply FY + current YTD - prior YTD only when the 10-Q is newer."""
    if annual is None:
        return TTMValue(None, "FY", annual_end, quarter_end, True)
    if not quarter_end or annual_end >= quarter_end:
        return TTMValue(annual, "FY", annual_end, quarter_end, False)
    if current_ytd is None or prior_ytd is None:
        return TTMValue(annual, "FY", annual_end, quarter_end, True)
    return TTMValue(
        annual + current_ytd - prior_ytd,
        "TTM",
        annual_end,
        quarter_end,
        False,
    )


def ttm_from_reports(
    annual_report: Mapping[str, object],
    quarter_report: Mapping[str, object] | None,
    block: str,
    key: str,
) -> TTMValue:
    """Select the TTM legs from normalized report payloads.

    Uses the last non-None annual point, matching the comparison and company
    renderers, and applies FY + current YTD - prior YTD only when the 10-Q is
    newer than the 10-K.
    """
    annual = last_value((annual_report.get(block) or {}).get(key, []))
    annual_end = annual_report["fiscal_year_ends"][-1]
    if not quarter_report:
        return ttm_value(annual, None, None, annual_end, None)
    q_end = (quarter_report.get("latest_10q") or {}).get("end")
    ytd_block = "ytd_income" if block == "income" else "ytd_cashflow"
    current = (quarter_report.get(ytd_block) or {}).get(key)
    prior = ((quarter_report.get("prior_year") or {}).get(ytd_block) or {}).get(key)
    return ttm_value(annual, current, prior, annual_end, q_end)


def latest_balance(
    annual_balance: Mapping[str, object],
    quarter_balance: Mapping[str, object] | None,
    annual_end: str,
    quarter_end: str | None,
) -> tuple[dict[str, object], str]:
    """Use the latest reported balance: 10-Q if newer, otherwise 10-K."""
    use_quarter = bool(
        quarter_balance and quarter_end and annual_end < quarter_end
    )
    block = quarter_balance if use_quarter else annual_balance
    flat = {key: last_value(value) for key, value in block.items()}
    return flat, (quarter_end if use_quarter else annual_end)


def latest_shares_date(
    annual_end: str,
    quarter_end: str | None,
    quarter_shares: float | None,
) -> str:
    """Return the report date of the share count selected by ``latest_shares``."""
    if (
        quarter_shares is not None
        and quarter_shares > 0
        and quarter_end
        and annual_end < quarter_end
    ):
        return quarter_end
    return annual_end


def net_cash(balance: Mapping[str, object]) -> float | None:
    cash = last_value(balance.get("cash"))
    if cash is None:
        return None
    if balance.get("marketable_total") is not None:
        securities = last_value(balance.get("marketable_total")) or 0.0
    else:
        securities = (
            (last_value(balance.get("marketable_securities_current")) or 0.0)
            + (last_value(balance.get("marketable_securities_noncurrent")) or 0.0)
            + (last_value(balance.get("short_term_investments")) or 0.0)
        )
    debt = last_value(balance.get("total_debt"))
    if debt is None:
        debt = (
            (last_value(balance.get("debt_current")) or 0.0)
            + (last_value(balance.get("debt_noncurrent")) or 0.0)
            + (last_value(balance.get("commercial_paper")) or 0.0)
        )
    return cash + securities - debt


def ebitda(operating_income: float | None, depreciation: float | None) -> float | None:
    if operating_income is None or depreciation is None:
        return None
    return operating_income + depreciation


def fcf(cfo: float | None, capex: float | None) -> float | None:
    if cfo is None or capex is None:
        return None
    return cfo - capex


def eps_from_net(net_income: float | None, shares: float | None) -> float | None:
    return safe_div(net_income, shares)


def pe(price: float | None, eps: float | None) -> float | None:
    return safe_div(price, eps)


def enterprise_value(
    market_cap: float | None, net_cash_value: float | None
) -> float | None:
    if market_cap is None or net_cash_value is None:
        return None
    return market_cap - net_cash_value


def ev_ebitda(
    enterprise_value_value: float | None, ebitda_value: float | None
) -> float | None:
    return safe_div(enterprise_value_value, ebitda_value)


def fcf_yield(fcf_value: float | None, market_cap: float | None) -> float | None:
    return pct(fcf_value, market_cap)


def nopat(operating_income: float | None, tax_rate: float = TAX_RATE) -> float | None:
    if operating_income is None:
        return None
    return operating_income * (1 - tax_rate)


def roic_gross_capital(
    nopat_value: float | None,
    equity: float | None,
    total_debt: float | None,
) -> float | None:
    if nopat_value is None or equity is None or total_debt is None:
        return None
    invested = equity + total_debt
    if invested <= 0:
        return None
    return pct(nopat_value, invested)
