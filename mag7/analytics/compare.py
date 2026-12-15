"""Build the Mag7 TTM comparison dataset.

TTM rules:
- If the latest 10-K is more recent than the latest 10-Q (AAPL in this dataset),
  the annual figures are already a trailing-twelve-month period.
- Otherwise TTM = latest annual + current YTD - prior-year YTD.
- Balance-sheet and market data use the latest available period (quarter or
  annual) and the latest committed price snapshot.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import median

import yaml

from mag7 import paths
from mag7.analytics.company_metrics import (
    ebitda,
    enterprise_value,
    eps_from_net,
    ev_ebitda,
    fcf,
    fcf_yield,
    latest_balance,
    latest_shares,
    latest_shares_date,
    net_cash as compute_net_cash,
    nopat,
    pe,
    last_value,
    roic_gross_capital,
    ttm_from_reports,
)
from mag7.analytics.metrics import pct, safe_div
from mag7.config import get_company
from mag7.normalize.periods import fiscal_year_label

TICKERS = ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"]
NARRATIVES_PATH = paths.CONFIG_PATH.parent / "narratives.yaml"


def _load_narratives() -> dict:
    if not NARRATIVES_PATH.exists():
        return {}
    return yaml.safe_load(NARRATIVES_PATH.read_text(encoding="utf-8")) or {}


def _load_price(ticker: str) -> dict:
    path = paths.price_path(ticker)
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        return {}
    row = rows[-1]
    try:
        return {
            "price": float(row["price"]),
            "as_of": row.get("as_of", ""),
            "source": row.get("source", "CSV"),
        }
    except (KeyError, TypeError, ValueError):
        return {}


def _ttm_window(fy: dict, q: dict | None, company, fallback: bool = False) -> str:
    annual = fy["fiscal_years"][-1]
    if not q:
        return f"{annual} (10-K)"
    q_end = q.get("latest_10q", {}).get("end")
    if not q_end or fy["fiscal_year_ends"][-1] >= q_end:
        return f"{annual} (10-K)"
    current = q.get("ytd", {}).get("label", "YTD actual")
    prior_end = q.get("prior_year_q3", {}).get("end")
    if prior_end:
        period = f"{current.split()[0]} {fiscal_year_label(prior_end, company.fiscal_year_end_month)}"
    else:
        period = "prior YTD"
    suffix = " (TTM unavailable)" if fallback else ""
    return f"{annual} + {current} − {period}{suffix}"


def _build_company(ticker: str, narratives: dict) -> dict:
    company = get_company(ticker)
    fy = json.loads(paths.annual_path(ticker).read_text(encoding="utf-8"))
    q = json.loads(paths.quarters_path(ticker).read_text(encoding="utf-8"))

    annual_end = fy["fiscal_year_ends"][-1]
    q_end = q.get("latest_10q", {}).get("end") if q else None

    revenue = ttm_from_reports(fy, q, "income", "revenue").value
    gross = ttm_from_reports(fy, q, "income", "gross_profit").value
    operating = ttm_from_reports(fy, q, "income", "operating_income").value
    net = ttm_from_reports(fy, q, "income", "net_income").value
    cfo = ttm_from_reports(fy, q, "cashflow", "cfo").value
    capex = ttm_from_reports(fy, q, "cashflow", "capex").value
    fcf_ttm = fcf(cfo, capex)
    if fcf_ttm is None:
        fcf_ttm = ttm_from_reports(fy, q, "cashflow", "fcf").value
    da = ttm_from_reports(fy, q, "cashflow", "depreciation_amortization").value
    sbc = ttm_from_reports(fy, q, "cashflow", "share_based_comp").value
    dividends = ttm_from_reports(fy, q, "cashflow", "dividends").value or 0.0
    buybacks = ttm_from_reports(fy, q, "cashflow", "buybacks").value or 0.0

    balance, balance_date = latest_balance(
        fy["balance"], (q or {}).get("balance"), annual_end, q_end
    )
    cash = balance.get("cash")
    debt_current = balance.get("debt_current") or 0.0
    debt_noncurrent = balance.get("debt_noncurrent") or 0.0
    total_debt = balance.get("total_debt") or (
        debt_current
        + debt_noncurrent
        + (balance.get("commercial_paper") or 0.0)
    )
    net_cash = compute_net_cash(balance)
    securities = None
    if cash is not None and total_debt is not None and net_cash is not None:
        securities = net_cash + total_debt - cash
    equity = balance.get("equity")
    assets = balance.get("total_assets")

    # Growth: latest quarter YoY, plus 5-year annual CAGR.
    growth_q = None
    if q and q.get("income", {}).get("revenue"):
        latest_rev = q["income"]["revenue"][-1]
        prior_rev = q.get("prior_year", {}).get("income", {}).get("revenue")
        growth_q = pct(latest_rev - prior_rev, prior_rev) if latest_rev is not None and prior_rev else None
    annual_revenue = fy["income"]["revenue"]
    cagr_5y = None
    if len(annual_revenue) >= 2 and annual_revenue[0] and annual_revenue[-1] is not None:
        n = len(annual_revenue) - 1
        cagr_5y = ((annual_revenue[-1] / annual_revenue[0]) ** (1 / n) - 1) * 100

    annual_shares = last_value(fy.get("meta", {}).get("shares_diluted", [])) or last_value(
        fy.get("meta", {}).get("shares_outstanding", [])
    )
    quarter_shares = last_value((q or {}).get("income", {}).get("shares_diluted", []))
    shares = latest_shares(annual_shares, quarter_shares, annual_end, q_end)
    shares_as_of = latest_shares_date(annual_end, q_end, quarter_shares)
    price_data = _load_price(ticker)
    price = price_data.get("price")
    market_cap = price * shares if price and shares else None

    market_path = paths.market_path(ticker)
    market_payload = (
        json.loads(market_path.read_text(encoding="utf-8"))
        if market_path.exists()
        else {}
    )
    market_forward = market_payload.get("forward") or {}
    market_ytd = market_payload.get("ytd") or {}

    gross_margin = pct(gross, revenue)
    operating_margin = pct(operating, revenue)
    net_margin = pct(net, revenue)
    fcf_margin = pct(fcf_ttm, revenue)
    roe = pct(net, equity)
    roa = pct(net, assets)
    invested = (equity or 0.0) + (total_debt or 0.0)
    roic_gross = roic_gross_capital(nopat(operating), equity, total_debt)
    ebitda_ttm = ebitda(operating, da)
    ev_ttm = enterprise_value(market_cap, net_cash)
    eps_ttm = eps_from_net(net, shares)
    if eps_ttm is None:
        eps_ttm = ttm_from_reports(fy, q, "income", "eps_diluted").value
    pe_ttm = pe(price, eps_ttm)
    ev_ebitda_ttm = ev_ebitda(ev_ttm, ebitda_ttm)
    fcf_yield_ttm = fcf_yield(fcf_ttm, market_cap)
    ebitda_fy = ebitda(
        last_value(fy.get("income", {}).get("operating_income", [])),
        last_value(fy.get("cashflow", {}).get("depreciation_amortization", [])),
    )
    fcf_fy = fcf(
        last_value(fy.get("cashflow", {}).get("cfo", [])),
        last_value(fy.get("cashflow", {}).get("capex", [])),
    )
    if fcf_fy is None:
        fcf_fy = last_value(fy.get("cashflow", {}).get("fcf", []))
    pe_fy = pe(price, last_value(fy.get("income", {}).get("eps_diluted", [])))
    ev_ebitda_fy = ev_ebitda(ev_ttm, ebitda_fy)
    fcf_yield_fy = fcf_yield(fcf_fy, market_cap)
    dividend_yield = pct(dividends, market_cap)
    net_cash_to_market_cap = pct(net_cash, market_cap)
    net_debt_ebitda = safe_div(-net_cash, ebitda_ttm) if net_cash is not None and ebitda_ttm else None
    rule40 = (growth_q + fcf_margin) if growth_q is not None and fcf_margin is not None else None
    fcf_conversion = pct(fcf_ttm, net)

    metric_results = {
        "revenue": ttm_from_reports(fy, q, "income", "revenue"),
        "net_income": ttm_from_reports(fy, q, "income", "net_income"),
        "operating_income": ttm_from_reports(fy, q, "income", "operating_income"),
        "depreciation_amortization": ttm_from_reports(
            fy, q, "cashflow", "depreciation_amortization"
        ),
        "cfo": ttm_from_reports(fy, q, "cashflow", "cfo"),
        "capex": ttm_from_reports(fy, q, "cashflow", "capex"),
    }
    metric_basis = {
        "revenue": metric_results["revenue"].basis,
        "net_income": metric_results["net_income"].basis,
        "operating_income": metric_results["operating_income"].basis,
        "ebitda_ttm": (
            "TTM"
            if metric_results["operating_income"].basis == "TTM"
            and metric_results["depreciation_amortization"].basis == "TTM"
            else "FY"
        ),
        "ev_ebitda_ttm": (
            "TTM"
            if metric_results["operating_income"].basis == "TTM"
            and metric_results["depreciation_amortization"].basis == "TTM"
            else "FY"
        ),
        "fcf_ttm": (
            "TTM"
            if metric_results["cfo"].basis == "TTM"
            and metric_results["capex"].basis == "TTM"
            else "FY"
        ),
        "fcf_yield_ttm": (
            "TTM"
            if metric_results["cfo"].basis == "TTM"
            and metric_results["capex"].basis == "TTM"
            else "FY"
        ),
        "pe_ttm": metric_results["net_income"].basis,
        "roic_gross_capital": metric_results["operating_income"].basis,
    }
    fallback_metrics = sorted(
        name
        for name, is_fallback in {
            "revenue": metric_results["revenue"].fallback,
            "net_income": metric_results["net_income"].fallback,
            "operating_income": metric_results["operating_income"].fallback,
            "ebitda_ttm": (
                metric_results["operating_income"].fallback
                or metric_results["depreciation_amortization"].fallback
            ),
            "ev_ebitda_ttm": (
                metric_results["operating_income"].fallback
                or metric_results["depreciation_amortization"].fallback
            ),
            "fcf_ttm": (
                metric_results["cfo"].fallback or metric_results["capex"].fallback
            ),
            "fcf_yield_ttm": (
                metric_results["cfo"].fallback or metric_results["capex"].fallback
            ),
            "pe_ttm": metric_results["net_income"].fallback,
            "roic_gross_capital": metric_results["operating_income"].fallback,
        }.items()
        if is_fallback
    )
    profile = narratives.get(ticker, {})
    return {
        "ticker": ticker,
        "name": company.name,
        "sector": company.sector,
        "color": company.colors.get("primary", "#175cd3"),
        "annual_latest": fy["fiscal_years"][-1],
        "quarter_latest": q.get("latest_10q", {}).get("label"),
        "balance_date": balance_date,
        "filings": {
            "annual": fy.get("filings", {}),
            "latest_10q": q.get("latest_10q", {}),
            "prior_year_10q": q.get("prior_year_q3", {}),
        },
        "ttm_window": _ttm_window(fy, q, company, bool(fallback_metrics)),
        "metric_basis": metric_basis,
        "fallback_metrics": fallback_metrics,
        "revenue": revenue,
        "gross_profit": gross,
        "operating_income": operating,
        "net_income": net,
        "cfo": cfo,
        "capex": capex,
        "fcf_ttm": fcf_ttm,
        "da": da,
        "sbc": sbc,
        "dividends": dividends,
        "buybacks": buybacks,
        "cash": cash,
        "securities": securities,
        "total_debt": total_debt,
        "net_cash": net_cash,
        "equity": equity,
        "assets": assets,
        "growth_q": growth_q,
        "cagr_5y": cagr_5y,
        "gross_margin": gross_margin,
        "operating_margin": operating_margin,
        "net_margin": net_margin,
        "fcf_margin": fcf_margin,
        "roe": roe,
        "roa": roa,
        "roic_gross_capital": roic_gross,
        "invested_capital": invested,
        "ebitda_ttm": ebitda_ttm,
        "ev_ttm": ev_ttm,
        "pe_ttm": pe_ttm,
        "ev_ebitda_ttm": ev_ebitda_ttm,
        "fcf_yield_ttm": fcf_yield_ttm,
        "dividend_yield": dividend_yield,
        "net_cash_to_market_cap": net_cash_to_market_cap,
        "net_debt_ebitda": net_debt_ebitda,
        "eps_ttm": eps_ttm,
        "pe_fy": pe_fy,
        "ev_ebitda_fy": ev_ebitda_fy,
        "fcf_yield_fy": fcf_yield_fy,
        "rule40": rule40,
        "fcf_conversion": fcf_conversion,
        "price": price,
        "price_date": price_data.get("as_of", ""),
        "price_source": price_data.get("source", ""),
        "shares_diluted": shares,
        "shares_as_of": shares_as_of,
        "market_cap": market_cap,
        "market": {
            "as_of": market_payload.get("price_as_of"),
            "forward_pe": market_payload.get("forward_pe"),
            "forward_fy": market_forward.get("fy"),
            "forward_eps": market_forward.get("eps"),
            "forward_analysts": market_forward.get("analysts"),
            "pe_median_5y": market_payload.get("pe_median_5y"),
            "pe_median_years_used": market_payload.get("pe_median_years_used"),
            "ytd_return_pct": market_ytd.get("return_pct"),
            "estimates_source": market_forward.get("source"),
            "history_source": market_payload.get("history_source"),
            "fetched_at": market_payload.get("fetched_at"),
        },
        "summary": profile.get("summary", ""),
        "strengths": profile.get("strengths", []),
        "weaknesses": profile.get("weaknesses", []),
        "risks": profile.get("risks", []),
        "opportunities": profile.get("opportunities", []),
    }


def build_comparison() -> dict:
    narratives = _load_narratives()
    companies = [_build_company(ticker, narratives) for ticker in TICKERS]
    companies.sort(key=lambda item: item.get("revenue") or 0, reverse=True)

    revenues = [c["revenue"] for c in companies if c.get("revenue") is not None]
    nets = [c["net_income"] for c in companies if c.get("net_income") is not None]
    fcfs = [c["fcf_ttm"] for c in companies if c.get("fcf_ttm") is not None]
    growths = [c["growth_q"] for c in companies if c.get("growth_q") is not None]
    pes = [c["pe_ttm"] for c in companies if c.get("pe_ttm") is not None and c["pe_ttm"] > 0]

    combined = {
        "companies": len(companies),
        "revenue": sum(revenues) if revenues else None,
        "net_income": sum(nets) if nets else None,
        "fcf_ttm": sum(fcfs) if fcfs else None,
        "median_growth": median(growths) if growths else None,
        "median_pe_ttm": median(pes) if pes else None,
        "net_cash_positive": sum(1 for c in companies if (c.get("net_cash") or 0) > 0),
        "net_cash_negative": sum(1 for c in companies if (c.get("net_cash") or 0) < 0),
    }

    return {
        "as_of_note": (
            "TTM built from the latest available 10-K/10-Q for each company. "
            "Period ends are not identical: NVDA Q3 FY2027 (Oct 2026), "
            "AAPL FY2026 (Sep 2026), MSFT Q1 FY2027 (Sep 2026) and GOOGL/AMZN/META/TSLA "
            "Q3 FY2026 (Sep 2026)."
        ),
        "companies": companies,
        "combined": combined,
        "methodology": [
            "TTM = latest fiscal year + current YTD − prior-year YTD, except AAPL, whose FY2026 10-K already covers twelve months.",
            "Each annual JSON stores the original 10-K accession and filing date; the quarterly JSON stores the latest 10-Q.",
            "The balance sheet uses the latest available quarter (or the 10-K for AAPL).",
            "Market cap = closing/last-sale price × diluted shares from the latest report.",
            "ROIC (comparison, gross capital) = EBIT TTM × (1 − 21%) / (equity + total debt), on gross capital; cash is not netted to avoid distortions at cash-rich companies.",
            "Net cash = cash + short-term investments and marketable securities − total financial debt (current + non-current + commercial paper). Strategic non-marketable investments are excluded.",
            "Rule of 40 = latest-quarter revenue growth + TTM FCF margin.",
            "Multiples are references and do not adjust for extraordinary items; GOOGL/AMZN/META include investment gains in some periods.",
        ],
    }


def main() -> int:
    report = build_comparison()
    paths.comparison_data_path().write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Saved: {paths.comparison_data_path()}")
    for company in report["companies"]:
        print(
            f"{company['ticker']:<6} revenue={company['revenue']/1e9:8.1f}B "
            f"growth={company['growth_q']:6.1f}% "
            f"op_margin={company['operating_margin']:6.1f}% "
            f"fcf={company['fcf_ttm']/1e9:8.1f}B"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
