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
from datetime import date
from pathlib import Path
from statistics import median

import yaml

from mag7 import paths
from mag7.analytics.metrics import pct, safe_div
from mag7.config import get_company
from mag7.normalize.periods import fiscal_year_label, quarter_label

TICKERS = ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"]
NARRATIVES_PATH = paths.CONFIG_PATH.parent / "narratives.yaml"
TAX_RATE = 0.21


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


def _last(seq):
    if not seq:
        return None
    for value in reversed(seq):
        if value is not None:
            return value
    return None


def _ttm_flow(fy: dict, q: dict | None, block: str, key: str):
    annual = _last(fy.get(block, {}).get(key, []))
    if annual is None:
        return None
    if not q:
        return annual
    annual_end = fy["fiscal_year_ends"][-1]
    q_end = q.get("latest_10q", {}).get("end")
    if not q_end or annual_end >= q_end:
        return annual
    ytd_block = "ytd_income" if block == "income" else "ytd_cashflow"
    current = (q.get(ytd_block) or {}).get(key)
    prior = ((q.get("prior_year") or {}).get(ytd_block) or {}).get(key)
    if current is None or prior is None:
        return annual
    return annual + current - prior


def _balance_context(fy: dict, q: dict | None):
    annual_end = fy["fiscal_year_ends"][-1]
    q_end = q.get("latest_10q", {}).get("end") if q else None
    use_quarter = bool(q and q_end and annual_end < q_end)
    block = q["balance"] if use_quarter else fy["balance"]
    end = q_end if use_quarter else annual_end

    def get(key, default=None):
        value = block.get(key, default)
        if isinstance(value, list):
            return _last(value)
        return value

    return get, end


def _ttm_basis(fy: dict, q: dict | None, company) -> str:
    annual = fy["fiscal_years"][-1]
    if not q:
        return f"{annual} (10-K)"
    q_end = q.get("latest_10q", {}).get("end")
    if not q_end or fy["fiscal_year_ends"][-1] >= q_end:
        return f"{annual} (10-K)"
    current = q.get("ytd", {}).get("label", "YTD actual")
    prior_end = q.get("prior_year_q3", {}).get("end")
    if prior_end:
        prior = quarter_label(prior_end, company.fiscal_year_end_month)
    else:
        prior = "YTD anterior"
    return f"{annual} + {current} − {prior}"


def _build_company(ticker: str, narratives: dict) -> dict:
    company = get_company(ticker)
    fy = json.loads(paths.annual_path(ticker).read_text(encoding="utf-8"))
    q = json.loads(paths.quarters_path(ticker).read_text(encoding="utf-8"))

    revenue = _ttm_flow(fy, q, "income", "revenue")
    gross = _ttm_flow(fy, q, "income", "gross_profit")
    operating = _ttm_flow(fy, q, "income", "operating_income")
    net = _ttm_flow(fy, q, "income", "net_income")
    cfo = _ttm_flow(fy, q, "cashflow", "cfo")
    capex = _ttm_flow(fy, q, "cashflow", "capex")
    fcf = _ttm_flow(fy, q, "cashflow", "fcf")
    if fcf is None and cfo is not None and capex is not None:
        fcf = cfo - capex
    da = _ttm_flow(fy, q, "cashflow", "depreciation_amortization")
    sbc = _ttm_flow(fy, q, "cashflow", "share_based_comp")
    dividends = _ttm_flow(fy, q, "cashflow", "dividends") or 0.0
    buybacks = _ttm_flow(fy, q, "cashflow", "buybacks") or 0.0

    get_balance, period_end = _balance_context(fy, q)
    cash = get_balance("cash")
    debt_current = get_balance("debt_current") or 0.0
    debt_noncurrent = get_balance("debt_noncurrent") or 0.0
    total_debt = get_balance("total_debt") or (debt_current + debt_noncurrent)
    net_cash = get_balance("net_cash")
    if net_cash is None:
        securities = (
            (get_balance("marketable_total") or 0.0)
            + (get_balance("marketable_securities_current") or 0.0)
            + (get_balance("marketable_securities_noncurrent") or 0.0)
            + (get_balance("short_term_investments") or 0.0)
        )
        net_cash = (cash or 0.0) + securities - (total_debt or 0.0)
    securities = None
    if cash is not None and total_debt is not None and net_cash is not None:
        securities = net_cash + total_debt - cash
    equity = get_balance("equity")
    assets = get_balance("total_assets")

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

    shares = _last(fy.get("meta", {}).get("shares_diluted", [])) or _last(
        fy.get("meta", {}).get("shares_outstanding", [])
    )
    price_data = _load_price(ticker)
    price = price_data.get("price")
    market_cap = price * shares if price and shares else None

    gross_margin = pct(gross, revenue)
    operating_margin = pct(operating, revenue)
    net_margin = pct(net, revenue)
    fcf_margin = pct(fcf, revenue)
    roe = pct(net, equity)
    roa = pct(net, assets)
    invested = (equity or 0.0) + (total_debt or 0.0)
    roic = pct((operating or 0.0) * (1 - TAX_RATE), invested) if invested and invested > 0 else None
    ebitda = (operating or 0.0) + (da or 0.0) if operating is not None else None
    ev = (market_cap - net_cash) if market_cap is not None and net_cash is not None else None
    pe = safe_div(market_cap, net)
    ev_ebitda = safe_div(ev, ebitda)
    fcf_yield = pct(fcf, market_cap)
    dividend_yield = pct(dividends, market_cap)
    net_cash_to_market_cap = pct(net_cash, market_cap)
    net_debt_ebitda = safe_div(-net_cash, ebitda) if net_cash is not None and ebitda else None
    eps_ttm = safe_div(net, shares)
    rule40 = (growth_q + fcf_margin) if growth_q is not None and fcf_margin is not None else None
    fcf_conversion = pct(fcf, net)

    profile = narratives.get(ticker, {})
    return {
        "ticker": ticker,
        "name": company.name,
        "sector": company.sector,
        "color": company.colors.get("primary", "#175cd3"),
        "annual_latest": fy["fiscal_years"][-1],
        "quarter_latest": q.get("latest_10q", {}).get("label"),
        "period_end": period_end,
        "filings": {
            "annual": fy.get("filings", {}),
            "latest_10q": q.get("latest_10q", {}),
        },
        "ttm_basis": _ttm_basis(fy, q, company),
        "revenue": revenue,
        "gross_profit": gross,
        "operating_income": operating,
        "net_income": net,
        "cfo": cfo,
        "capex": capex,
        "fcf": fcf,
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
        "roic": roic,
        "invested_capital": invested,
        "ebitda": ebitda,
        "ev": ev,
        "pe": pe,
        "ev_ebitda": ev_ebitda,
        "fcf_yield": fcf_yield,
        "dividend_yield": dividend_yield,
        "net_cash_to_market_cap": net_cash_to_market_cap,
        "net_debt_ebitda": net_debt_ebitda,
        "eps_ttm": eps_ttm,
        "rule40": rule40,
        "fcf_conversion": fcf_conversion,
        "price": price,
        "price_date": price_data.get("as_of", ""),
        "price_source": price_data.get("source", ""),
        "shares_diluted": shares,
        "market_cap": market_cap,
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
    fcfs = [c["fcf"] for c in companies if c.get("fcf") is not None]
    growths = [c["growth_q"] for c in companies if c.get("growth_q") is not None]
    pes = [c["pe"] for c in companies if c.get("pe") is not None and c["pe"] > 0]

    combined = {
        "companies": len(companies),
        "revenue": sum(revenues) if revenues else None,
        "net_income": sum(nets) if nets else None,
        "fcf": sum(fcfs) if fcfs else None,
        "median_growth": median(growths) if growths else None,
        "median_pe": median(pes) if pes else None,
        "net_cash_positive": sum(1 for c in companies if (c.get("net_cash") or 0) > 0),
        "net_cash_negative": sum(1 for c in companies if (c.get("net_cash") or 0) < 0),
    }

    return {
        "generated_at": date.today().isoformat(),
        "as_of_note": (
            "TTM construido con el último 10-K/10-Q disponible de cada empresa. "
            "Las fechas de cierre no son idénticas: NVDA Q3 FY2027 (oct-2026), "
            "AAPL FY2026 (sep-2026), MSFT Q1 FY2027 (sep-2026) y GOOGL/AMZN/META/TSLA "
            "Q3 FY2026 (sep-2026)."
        ),
        "companies": companies,
        "combined": combined,
        "methodology": [
            "TTM = último año fiscal + YTD actual − YTD del año anterior, salvo AAPL, cuyo 10-K FY2026 ya es un periodo de doce meses.",
            "Cada JSON anual guarda accession y fecha de presentación del 10-K original; el JSON trimestral guarda el 10-Q más reciente.",
            "El balance usa el último trimestre disponible (o el 10-K en AAPL).",
            "Capitalización = precio de cierre/last sale × acciones diluidas del último reporte.",
            "ROIC = EBIT TTM × (1 − 21%) / (patrimonio + deuda total), sobre capital bruto; no descuenta la caja para evitar distorsiones en empresas con mucha liquidez.",
            "Caja neta = efectivo + inversiones a corto plazo y valores negociables − deuda financiera total (corriente + no corriente + commercial paper). Excluye inversiones estratégicas no negociables.",
            "Rule of 40 = crecimiento de ingresos del último trimestre + margen FCF TTM.",
            "Los múltiplos son referencias y no incorporan ajustes por partidas extraordinarias; GOOGL/AMZN/META incluyen ganancias de inversiones en algunos periodos.",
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
            f"fcf={company['fcf']/1e9:8.1f}B"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
