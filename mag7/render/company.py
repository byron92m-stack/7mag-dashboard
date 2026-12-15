#!/usr/bin/env python3
"""Generic self-contained company dashboard.

This is the reusable renderer for the multi-company phase. NVDA keeps its
custom Phase 1 dashboard; every other tenant can use this profile with the
normalized annual/quarterly JSON and the company registry.
"""

from __future__ import annotations

import argparse
import csv
import json
from html import escape
from pathlib import Path

import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from mag7 import paths
from mag7.analytics.company_metrics import (
    ebitda as compute_ebitda,
    enterprise_value,
    eps_from_net,
    ev_ebitda as compute_ev_ebitda,
    fcf as compute_fcf,
    fcf_yield as compute_fcf_yield,
    latest_balance,
    latest_shares,
    latest_shares_date,
    last_value,
    net_cash as compute_net_cash,
    pe as compute_pe,
    ttm_from_reports,
)
from mag7.render.market import market_note_html, market_rows

from mag7.analytics.metrics import (
    fmt_b,
    fmt_eps,
    fmt_m,
    fmt_pct,
    fmt_signed,
    fmt_x,
    pct,
    safe_div,
    yoy,
)
from mag7.config import Company, get_company
from mag7.normalize.periods import quarter_label

CSS = """
:root {
  --primary: __PRIMARY__;
  --dark: __DARK__;
  --bg: #f6f7f9;
  --card: #ffffff;
  --line: #dfe3e8;
  --text: #1d1d1f;
  --muted: #667085;
  --green: #067647;
  --red: #b42318;
  --amber: #b54708;
  --blue: #175cd3;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  color: var(--text);
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Inter, Arial, sans-serif;
  background: linear-gradient(180deg, #ffffff, var(--bg) 38%, var(--bg));
  min-height: 100vh;
}
.wrap { max-width: 1240px; margin: 0 auto; padding: 34px 22px 70px; }
header { display: flex; justify-content: space-between; align-items: flex-start; gap: 24px; flex-wrap: wrap; margin-bottom: 18px; }
.eyebrow { font-size: 11px; letter-spacing: .16em; text-transform: uppercase; color: var(--primary); font-weight: 800; }
h1 { font-size: clamp(28px, 4vw, 48px); line-height: 1.05; margin: 8px 0 6px; letter-spacing: -.03em; }
h1 span { color: var(--muted); font-weight: 600; font-size: .5em; display: block; margin-top: 6px; }
.sub { color: var(--muted); margin: 0; font-size: 14px; max-width: 760px; }
.meta { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; font-size: 12px; color: var(--muted); }
.pill { border: 1px solid color-mix(in srgb, var(--primary) 35%, white); background: color-mix(in srgb, var(--primary) 8%, white); color: var(--primary); padding: 6px 11px; border-radius: 999px; font-weight: 700; font-size: 11px; }
.kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 18px 0; }
.kpi { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px; box-shadow: 0 12px 30px rgba(16, 24, 40, .05); }
.kpi .label { color: var(--muted); font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; }
.kpi .value { font-size: 26px; font-weight: 800; margin-top: 5px; letter-spacing: -.02em; }
.kpi .delta { color: var(--muted); font-size: 12px; margin-top: 3px; }
.kpi.green .value { color: var(--green); }
.kpi.orange .value { color: var(--amber); }
.tabs { display: flex; flex-wrap: wrap; gap: 6px; margin: 18px 0; }
.tab-btn { background: var(--card); border: 1px solid var(--line); padding: 9px 14px; border-radius: 9px; cursor: pointer; font-size: 13px; font-weight: 700; color: var(--muted); }
.tab-btn.active { background: var(--primary); color: white; border-color: var(--primary); }
.tab-content { display: none; }
.tab-content.active { display: block; }
h2 { font-size: 20px; margin: 26px 0 12px; letter-spacing: -.01em; }
h3 { font-size: 16px; margin: 20px 0 10px; }
.grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 12px; box-shadow: 0 12px 30px rgba(16, 24, 40, .04); }
.table-wrap { width: 100%; overflow-x: auto; margin-bottom: 18px; }
table.data-table { width: 100%; border-collapse: collapse; font-size: 12.5px; background: var(--card); border-radius: 10px; overflow: hidden; box-shadow: 0 8px 24px rgba(16, 24, 40, .04); }
table.data-table th { background: var(--dark); color: white; padding: 9px 8px; text-align: left; font-weight: 700; white-space: nowrap; }
table.data-table td { padding: 8px; border-bottom: 1px solid #eef0f3; white-space: nowrap; }
table.data-table tr:hover { background: #f8fafc; }
table.data-table tr:last-child td { font-weight: 700; background: #f2f6fb; }
.note { background: #fff; border-left: 4px solid var(--primary); padding: 12px 14px; border-radius: 8px; color: #475467; font-size: 13px; margin: 14px 0; }
.alert { background: #fff8f7; border-left: 4px solid var(--red); padding: 12px 14px; border-radius: 8px; color: #7a271a; font-size: 13px; margin: 14px 0; }
footer { color: var(--muted); font-size: 12px; margin-top: 34px; border-top: 1px solid var(--line); padding-top: 14px; }
code { background: #eef2f6; padding: 1px 5px; border-radius: 4px; }
@media (max-width: 900px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .grid2 { grid-template-columns: 1fr; }
  .meta { align-items: flex-start; }
}
"""


def _layout(title: str, height: int = 360) -> dict:
    return dict(
        title=dict(text=title, font=dict(size=14)),
        template="plotly_white",
        height=height,
        margin=dict(l=55, r=25, t=72, b=45),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
    )


def _table(headers: list[str], rows: list[list[str]], table_id: str) -> str:
    th = "".join(f"<th>{escape(str(h))}</th>" for h in headers)
    trs = "".join(
        "<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>"
        for row in rows
    )
    return (
        f'<div class="table-wrap"><table id="{table_id}" class="data-table">'
        f"<thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>"
    )


def _load_price(path: Path | None) -> dict:
    if not path or not path.exists():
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


def _basis_label(name: str, basis: str, fallback: bool) -> str:
    if basis == "TTM":
        return f"{name} (TTM)"
    return f"{name} (FY, TTM unavailable)" if fallback else f"{name} (FY)"


def build_dashboard(
    D: dict,
    Q: dict | None = None,
    price: dict | None = None,
    company: Company | None = None,
    market: dict | None = None,
) -> str:
    company = company or get_company(D["ticker"])
    years = D["fiscal_years"]
    ends = D["fiscal_year_ends"]
    income = D["income"]
    balance = D["balance"]
    cashflow = D["cashflow"]
    meta = D.get("meta", {})
    segments = D.get("segments", {})
    price = price or {}
    segments_note = D.get("segments_note") or (
        "Segments configured in config/companies.yaml. "
        "You can change them without touching the code."
    )

    revenue = income["revenue"]
    gross = income["gross_profit"]
    ebit = income["operating_income"]
    net = income["net_income"]
    eps = income["eps_diluted"]
    equity = balance["equity"]
    assets = balance["total_assets"]
    current_assets = balance["current_assets"]
    current_liabilities = balance["current_liabilities"]
    total_debt = balance.get("total_debt")
    if not total_debt or len(total_debt) != len(years):
        total_debt = [
            (balance.get("commercial_paper", [0] * len(years))[i] or 0)
            + (balance.get("debt_current", [0] * len(years))[i] or 0)
            + (balance.get("debt_noncurrent", [0] * len(years))[i] or 0)
            for i in range(len(years))
        ]
    net_cash = balance.get("net_cash")
    if not net_cash or len(net_cash) != len(years):
        net_cash = [
            (balance.get("cash", [0] * len(years))[i] or 0)
            + (balance.get("marketable_securities_current", [0] * len(years))[i] or 0)
            + (balance.get("marketable_securities_noncurrent", [0] * len(years))[i] or 0)
            - (total_debt[i] or 0)
            for i in range(len(years))
        ]

    q_end = (Q.get("latest_10q") or {}).get("end") if Q else None
    latest_bal, balance_date = latest_balance(balance, (Q or {}).get("balance"), ends[-1], q_end)
    latest_net_cash = compute_net_cash(latest_bal)

    fcf = cashflow["fcf"]
    cfo = cashflow["cfo"]
    capex = cashflow["capex"]
    da = cashflow.get("depreciation_amortization", [None] * len(years))
    dividends = cashflow.get("dividends", [None] * len(years))

    gross_margin = [pct(g, r) for g, r in zip(gross, revenue)]
    op_margin = [pct(o, r) for o, r in zip(ebit, revenue)]
    net_margin = [pct(n, r) for n, r in zip(net, revenue)]
    fcf_margin = [pct(f, r) for f, r in zip(fcf, revenue)]
    roe = [pct(n, e) for n, e in zip(net, equity)]
    roa = [pct(n, a) for n, a in zip(net, assets)]
    current_ratio = [safe_div(ca, cl) for ca, cl in zip(current_assets, current_liabilities)]
    debt_equity = [safe_div(td, e) for td, e in zip(total_debt, equity)]
    rev_growth = yoy(revenue)
    eps_growth = yoy(eps)
    ebitda = [
        (o or 0) + (d or 0) if o is not None else None
        for o, d in zip(ebit, da)
    ]

    last = len(years) - 1
    price_value = price.get("price")
    shares_diluted = meta.get("shares_diluted") or meta.get("shares_outstanding") or []
    annual_shares = last_value(shares_diluted)
    quarter_shares = last_value((Q or {}).get("income", {}).get("shares_diluted", []))
    shares_last = latest_shares(annual_shares, quarter_shares, ends[-1], q_end)
    shares_as_of = latest_shares_date(ends[-1], q_end, quarter_shares)
    market_cap_meta = meta.get("market_cap") or []
    market_cap_last = market_cap_meta[last] if market_cap_meta else None
    market_cap_current = price_value * shares_last if price_value and shares_last else market_cap_last
    pe_current = compute_pe(price_value, eps[last])
    ttm_net_result = ttm_from_reports(D, Q, "income", "net_income")
    ttm_net = ttm_net_result.value
    ttm_eps = eps_from_net(ttm_net, shares_last)
    if ttm_eps is None:
        ttm_eps = ttm_from_reports(D, Q, "income", "eps_diluted").value
    pe_ttm = compute_pe(price_value, ttm_eps)
    ttm_ebit_result = ttm_from_reports(D, Q, "income", "operating_income")
    ttm_da_result = ttm_from_reports(D, Q, "cashflow", "depreciation_amortization")
    ebitda_ttm = compute_ebitda(ttm_ebit_result.value, ttm_da_result.value)
    ttm_cfo_result = ttm_from_reports(D, Q, "cashflow", "cfo")
    ttm_capex_result = ttm_from_reports(D, Q, "cashflow", "capex")
    ttm_fcf_result = ttm_from_reports(D, Q, "cashflow", "fcf")
    ttm_fcf = compute_fcf(ttm_cfo_result.value, ttm_capex_result.value)
    if ttm_fcf is None:
        ttm_fcf = ttm_fcf_result.value
    ev_current = enterprise_value(market_cap_current, net_cash[last])
    ev_ttm = enterprise_value(market_cap_current, latest_net_cash)
    ev_ebitda = compute_ev_ebitda(ev_current, ebitda[last])
    ev_ebitda_ttm = compute_ev_ebitda(ev_ttm, ebitda_ttm)
    fcf_yield = compute_fcf_yield(fcf[last], market_cap_current)
    fcf_yield_ttm = compute_fcf_yield(ttm_fcf, market_cap_current)
    div_yield = pct(dividends[last], market_cap_current) if market_cap_current and dividends[last] else None
    ev_basis = (
        "TTM"
        if ttm_ebit_result.basis == "TTM" and ttm_da_result.basis == "TTM"
        else "FY"
    )
    fcf_basis = (
        "TTM"
        if ttm_cfo_result.basis == "TTM" and ttm_capex_result.basis == "TTM"
        else "FY"
    )
    pe_ttm_label = _basis_label(
        "P/E", ttm_net_result.basis, ttm_net_result.fallback
    )
    ev_ebitda_ttm_label = _basis_label(
        "EV/EBITDA",
        ev_basis,
        ttm_ebit_result.fallback or ttm_da_result.fallback,
    )
    fcf_yield_ttm_label = _basis_label(
        "FCF yield",
        fcf_basis,
        ttm_cfo_result.fallback or ttm_capex_result.fallback,
    )
    pe_delta = (
        f"FY {years[last]}: {fmt_x(pe_current, 1)} · EPS (TTM) {fmt_eps(ttm_eps)}"
        if ttm_net_result.basis == "TTM"
        else f"Latest 10-K basis · EPS (FY) {fmt_eps(eps[last])}"
    )
    fcf_delta = (
        f"FY {years[last]}: {fmt_pct(fcf_yield)} · Div {fmt_pct(div_yield)}"
        if fcf_basis == "TTM"
        else f"Latest 10-K basis · Div {fmt_pct(div_yield)}"
    )

    figs: dict[str, go.Figure] = {}

    # 1. Revenue vs net income
    f = make_subplots(specs=[[{"secondary_y": True}]])
    f.add_trace(
        go.Bar(x=years, y=[v / 1e9 for v in revenue], name="Revenue", marker_color=company.colors.get("primary", "#175cd3")),
        secondary_y=False,
    )
    f.add_trace(
        go.Scatter(x=years, y=[v / 1e9 for v in net], name="Net income", mode="lines+markers", line=dict(color="#067647", width=3)),
        secondary_y=True,
    )
    f.update_layout(**_layout("Revenue vs Net Income (USD B)"))
    f.update_yaxes(title_text="Revenue (USD B)", secondary_y=False, tickprefix="$", ticksuffix="B")
    f.update_yaxes(title_text="Net income (USD B)", secondary_y=True, tickprefix="$", ticksuffix="B")
    figs["chart1"] = f

    # 2. Margins
    f = go.Figure()
    for name, values, color in [
        ("Gross margin", gross_margin, company.colors.get("primary", "#175cd3")),
        ("Operating margin", op_margin, "#175cd3"),
        ("Net margin", net_margin, "#067647"),
    ]:
        f.add_trace(go.Scatter(x=years, y=values, name=name, mode="lines+markers", line=dict(width=3, color=color)))
    f.update_layout(**_layout("Margins (%)"), yaxis_title="%")
    f.update_yaxes(ticksuffix="%")
    figs["chart2"] = f

    # 3. Cash flow
    f = go.Figure()
    f.add_trace(go.Bar(x=years, y=[v / 1e9 for v in cfo], name="CFO", marker_color=company.colors.get("primary", "#175cd3")))
    f.add_trace(go.Bar(x=years, y=[-(v or 0) / 1e9 for v in capex], name="Capex", marker_color="#98a2b3"))
    f.add_trace(go.Scatter(x=years, y=[v / 1e9 for v in fcf], name="FCF", mode="lines+markers", line=dict(color="#067647", width=3)))
    f.update_layout(**_layout("Cash Flow and FCF (USD B)"), barmode="relative")
    f.update_yaxes(tickprefix="$", ticksuffix="B")
    figs["chart3"] = f

    # 4. Balance
    f = go.Figure()
    f.add_trace(go.Bar(x=years, y=[v / 1e9 for v in assets], name="Assets", marker_color="#98a2b3"))
    f.add_trace(go.Bar(x=years, y=[v / 1e9 for v in balance["total_liabilities"]], name="Liabilities", marker_color="#f04438"))
    f.add_trace(go.Bar(x=years, y=[v / 1e9 for v in equity], name="Equity", marker_color=company.colors.get("dark", "#1d1d1f")))
    f.update_layout(**_layout("Assets, Liabilities and Equity (USD B)"), barmode="group")
    f.update_yaxes(tickprefix="$", ticksuffix="B")
    figs["chart4"] = f

    # 5. Latest-year segments
    segment_labels = list(segments)
    if segment_labels:
        f = go.Figure(
            go.Bar(
                x=segment_labels,
                y=[(segments[label][last] or 0) / 1e9 for label in segment_labels],
                marker_color=company.colors.get("primary", "#175cd3"),
                text=[fmt_b(segments[label][last]) for label in segment_labels],
                textposition="outside",
            )
        )
        f.update_layout(**_layout(f"Revenue by Segment — {years[last]} (USD B)"))
        f.update_yaxes(tickprefix="$", ticksuffix="B")
        figs["chart5"] = f

    # Quarterly charts
    q_available = bool(Q and Q.get("periods"))
    if q_available:
        q = Q
        q_labels = [p["label"] for p in q["periods"]]
        q3 = len(q_labels) - 1
        q_rev = q["income"]["revenue"]
        q_net = q["income"]["net_income"]
        q_gross = q["income"]["gross_profit"]
        q_op = q["income"]["operating_income"]
        q_prior = q["prior_year"]["income"]
        prior_label = quarter_label(
            q["prior_year_q3"]["end"], company.fiscal_year_end_month
        )
        qx = [prior_label, *q_labels]
        q_rev_all = [q_prior["revenue"], *q_rev]
        q_net_all = [q_prior["net_income"], *q_net]
        q_gm_all = [pct(q_prior["gross_profit"], q_prior["revenue"]), *[pct(g, r) for g, r in zip(q_gross, q_rev)]]
        q_om_all = [pct(q_prior["operating_income"], q_prior["revenue"]), *[pct(o, r) for o, r in zip(q_op, q_rev)]]
        q_nm_all = [pct(q_prior["net_income"], q_prior["revenue"]), *[pct(n, r) for n, r in zip(q_net, q_rev)]]

        f = make_subplots(specs=[[{"secondary_y": True}]])
        f.add_trace(go.Bar(x=qx, y=[v / 1e9 for v in q_rev_all], name="Revenue", marker_color=company.colors.get("primary", "#175cd3")), secondary_y=False)
        f.add_trace(go.Scatter(x=qx, y=[v / 1e9 for v in q_net_all], name="Net income", mode="lines+markers", line=dict(color="#067647", width=3)), secondary_y=True)
        f.update_layout(**_layout("Revenue vs Net Income by Quarter (USD B)"))
        f.update_yaxes(title_text="Revenue (USD B)", secondary_y=False, tickprefix="$", ticksuffix="B")
        f.update_yaxes(title_text="Net income (USD B)", secondary_y=True, tickprefix="$", ticksuffix="B")
        figs["chart6"] = f

        f = go.Figure()
        for name, values, color in [
            ("Gross margin", q_gm_all, company.colors.get("primary", "#175cd3")),
            ("Operating margin", q_om_all, "#175cd3"),
            ("Net margin", q_nm_all, "#067647"),
        ]:
            f.add_trace(go.Scatter(x=qx, y=values, name=name, mode="lines+markers", line=dict(width=3, color=color)))
        f.update_layout(**_layout("Quarterly Margins (%)"), yaxis_title="%")
        f.update_yaxes(ticksuffix="%")
        figs["chart7"] = f

        mkt = q["segments"].get("market_platform", {})
        if mkt.get("labels"):
            mkt_rev = mkt["revenue"]
            f = go.Figure()
            f.add_trace(go.Bar(x=mkt["labels"], y=[(v or 0) / 1e9 for v in mkt_rev["q3_fy_current"]], name=q_labels[-1], marker_color=company.colors.get("primary", "#175cd3")))
            f.add_trace(go.Bar(x=mkt["labels"], y=[(v or 0) / 1e9 for v in mkt_rev["q3_fy_prior"]], name=prior_label, marker_color="#98a2b3"))
            f.update_layout(**_layout("Revenue by Product: Current Quarter vs Prior Year (USD B)"), barmode="group")
            f.update_yaxes(tickprefix="$", ticksuffix="B")
            figs["chart8"] = f

    # ---------- Tables ----------
    income_rows = [
        ["Revenue", *[fmt_m(v) for v in revenue]],
        ["Cost of revenue", *[fmt_m(v, paren=True) for v in income["cost_of_revenue"]]],
        ["Gross profit", *[fmt_m(v) for v in gross]],
        ["Research and development", *[fmt_m(v, paren=True) for v in income.get("research_development", [None] * len(years))]],
        ["Sales, general and administrative", *[fmt_m(v, paren=True) for v in income.get("selling_general_admin", [None] * len(years))]],
        ["Operating expenses", *[fmt_m(v, paren=True) for v in income["operating_expenses"]]],
        ["Operating income", *[fmt_m(v) for v in ebit]],
        ["Other income/(expenses)", *[fmt_m(v) for v in income.get("nonoperating_income", [None] * len(years))]],
        ["Pre-tax income", *[fmt_m(v) for v in income.get("pretax_income", [None] * len(years))]],
        ["Income tax", *[fmt_m(v, paren=True) for v in income.get("income_tax", [None] * len(years))]],
        ["Net income", *[fmt_m(v) for v in net]],
        ["Diluted EPS (USD)", *[fmt_eps(v) for v in eps]],
    ]
    table_income = _table(["Item", *years], income_rows, "table-income")

    bal = balance

    def b(key: str, i: int) -> str:
        values = bal.get(key)
        return fmt_m(values[i]) if values and i < len(values) else "—"

    if company.balance_rows:
        balance_rows = [
            [item["label"], b(item["key"], last), b(item["key"], last - 1)]
            for item in company.balance_rows
        ]
    else:
        balance_rows = [
            ["Cash and equivalents", b("cash", last), b("cash", last - 1)],
            ["Total assets", b("total_assets", last), b("total_assets", last - 1)],
            ["Total liabilities", b("total_liabilities", last), b("total_liabilities", last - 1)],
            ["Total equity", b("equity", last), b("equity", last - 1)],
        ]
    table_balance = _table(["Item", years[last], years[last - 1]], balance_rows, "table-balance")

    cf_rows = [
        ["Operating cash flow (CFO)", *[fmt_m(v) for v in cfo]],
        ["Capex", *[fmt_m(v, paren=True) for v in capex]],
        ["Free cash flow (FCF)", *[fmt_m(v) for v in fcf]],
        ["Investing cash flow (CFI)", *[fmt_m(v) for v in cashflow.get("cfi", [None] * len(years))]],
        ["Financing cash flow (CFF)", *[fmt_m(v) for v in cashflow.get("cff", [None] * len(years))]],
        ["Dividends", *[fmt_m(v, paren=True) for v in dividends]],
        ["Share repurchases", *[fmt_m(v, paren=True) for v in cashflow.get("buybacks", [None] * len(years))]],
        ["Depreciation and amortization", *[fmt_m(v) for v in da]],
        ["Share-based compensation", *[fmt_m(v) for v in cashflow.get("share_based_comp", [None] * len(years))]],
    ]
    table_cashflow = _table(["Item", *years], cf_rows, "table-cashflow")

    ratio_rows = [
        ["Revenue growth", *[fmt_pct(v) for v in rev_growth]],
        ["EPS growth", *[fmt_pct(v) for v in eps_growth]],
        ["Gross margin", *[fmt_pct(v) for v in gross_margin]],
        ["Operating margin", *[fmt_pct(v) for v in op_margin]],
        ["Net margin", *[fmt_pct(v) for v in net_margin]],
        ["ROE", *[fmt_pct(v) for v in roe]],
        ["ROA", *[fmt_pct(v) for v in roa]],
        ["Current ratio", *[fmt_x(v) for v in current_ratio]],
        ["Debt / Equity", *[fmt_x(v) for v in debt_equity]],
        ["FCF / Revenue", *[fmt_pct(v) for v in fcf_margin]],
        ["Net cash", *[fmt_b(v) for v in net_cash]],
    ]
    table_ratios = _table(["Metric", *years], ratio_rows, "table-ratios")

    if segment_labels:
        segment_rows = []
        for label in segment_labels:
            values = segments[label]
            latest = values[last]
            share = pct(latest, revenue[last]) if latest is not None else None
            segment_rows.append([label, *[fmt_m(v) for v in values], fmt_pct(share)])
        table_segments = _table(
            ["Segment", *years, f"Mix {years[last]}"], segment_rows, "table-segments"
        )
    else:
        table_segments = '<div class="note">No segments configured for this company.</div>'

    # Quarterly tables
    table_q_income = table_q_balance = table_q_cashflow = table_q_segments = table_q_geo = ""
    table_q_geography = ""
    q_note = ""
    if q_available:
        q = Q
        q_labels = [p["label"] for p in q["periods"]]
        q3 = len(q_labels) - 1
        qi = q["income"]
        qb = q["balance"]
        qc = q["cashflow"]
        qy = q["ytd_income"]
        qyc = q["ytd_cashflow"]
        qp = q["prior_year"]
        prior_label = quarter_label(
            q["prior_year_q3"]["end"], company.fiscal_year_end_month
        )

        q_show_ytd = not q.get("ytd", {}).get("redundant", False)

        def q_row(label, values, ytd_value, eps=False, paren=False):
            formatter = fmt_eps if eps else (lambda v: fmt_m(v, paren=paren))
            cells = [label, *[formatter(v) for v in values]]
            if q_show_ytd:
                cells.append(formatter(ytd_value))
            return cells

        q_income_rows = [
            q_row("Revenue", qi["revenue"], qy["revenue"]),
            q_row("Cost of revenue", qi["cost_of_revenue"], qy["cost_of_revenue"], paren=True),
            q_row("Gross profit", qi["gross_profit"], qy["gross_profit"]),
            q_row("Operating expenses", qi["operating_expenses"], qy["operating_expenses"], paren=True),
            q_row("Operating income", qi["operating_income"], qy["operating_income"]),
            q_row("Net income", qi["net_income"], qy["net_income"]),
            q_row("Diluted EPS", qi["eps_diluted"], qy["eps_diluted"], eps=True),
        ]
        q_income_headers = ["Item", *q_labels] + (
            [q["ytd"]["label"]] if q_show_ytd else []
        )
        table_q_income = _table(q_income_headers, q_income_rows, "table-q-income")

        def qb_row(label: str, key: str) -> list[str]:
            values = qb.get(key)
            prior = qp["balance"].get(key)
            return [
                label,
                fmt_m(values[q3]) if values and q3 < len(values) else "—",
                fmt_m(values[q3 - 1]) if values and q3 >= 1 else "—",
                fmt_m(prior),
            ]

        if company.balance_rows:
            q_balance_rows = [
                qb_row(item["label"], item["key"]) for item in company.balance_rows
            ]
        else:
            q_balance_rows = [
                qb_row("Cash and equivalents", "cash"),
                qb_row("Total assets", "total_assets"),
                qb_row("Total liabilities", "total_liabilities"),
                qb_row("Total equity", "equity"),
            ]
        table_q_balance = _table(
            ["Item", q_labels[-1], q_labels[-2] if q3 >= 1 else "—", prior_label],
            q_balance_rows,
            "table-q-balance",
        )

        q_cf_rows = [
            q_row("CFO", qc["cfo"], qyc["cfo"]),
            q_row("Capex", qc["capex"], qyc["capex"], paren=True),
            q_row("FCF", qc["fcf"], qyc["fcf"]),
            q_row("CFI", qc["cfi"], qyc["cfi"]),
            q_row("CFF", qc["cff"], qyc["cff"]),
            q_row("Dividends", qc["dividends"], qyc["dividends"], paren=True),
            q_row("Share repurchases", qc["buybacks"], qyc["buybacks"], paren=True),
        ]
        q_cf_headers = ["Item", *q_labels] + (
            [q["ytd"]["label"]] if q_show_ytd else []
        )
        table_q_cashflow = _table(q_cf_headers, q_cf_rows, "table-q-cashflow")

        q_seg_rows = []
        seg_q = q["segments"].get("market_platform", {})
        if seg_q.get("labels"):
            for i, label in enumerate(seg_q["labels"]):
                cur = seg_q["revenue"]["q3_fy_current"][i]
                pri = seg_q["revenue"]["q3_fy_prior"][i]
                ytd = seg_q["revenue"]["ytd_current"][i]
                row = [
                    label,
                    fmt_m(cur),
                    fmt_m(pri),
                    fmt_pct(pct(cur - pri, pri) if cur is not None and pri else None),
                ]
                if q_show_ytd:
                    row.append(fmt_m(ytd))
                q_seg_rows.append(row)
            headers = ["Product", q_labels[-1], prior_label, "Chg. %"] + (
                [q["ytd"]["label"]] if q_show_ytd else []
            )
            table_q_segments = _table(headers, q_seg_rows, "table-q-segments")

        geo_q = q["segments"].get("reportable", {})
        if geo_q.get("labels"):
            geo_rows = []
            for i, label in enumerate(geo_q["labels"]):
                cur = geo_q["revenue"]["q3_fy_current"][i]
                pri = geo_q["revenue"]["q3_fy_prior"][i]
                ytd = geo_q["revenue"]["ytd_current"][i]
                row = [
                    label,
                    fmt_m(cur),
                    fmt_m(pri),
                    fmt_pct(pct(cur - pri, pri) if cur is not None and pri else None),
                ]
                if q_show_ytd:
                    row.append(fmt_m(ytd))
                geo_rows.append(row)
            headers = ["Segment", q_labels[-1], prior_label, "Chg. %"] + (
                [q["ytd"]["label"]] if q_show_ytd else []
            )
            table_q_geo = _table(headers, geo_rows, "table-q-geo")

        geography_q = q["segments"].get("geography", {})
        if geography_q.get("labels") and any(
            v is not None for v in geography_q["revenue"]["q3_fy_current"]
        ):
            geography_rows = []
            for i, label in enumerate(geography_q["labels"]):
                cur = geography_q["revenue"]["q3_fy_current"][i]
                pri = geography_q["revenue"]["q3_fy_prior"][i]
                ytd = geography_q["revenue"]["ytd_current"][i]
                row = [
                    label,
                    fmt_m(cur),
                    fmt_m(pri),
                    fmt_pct(pct(cur - pri, pri) if cur is not None and pri else None),
                ]
                if q_show_ytd:
                    row.append(fmt_m(ytd))
                geography_rows.append(row)
            headers = ["Geography", q_labels[-1], prior_label, "Chg. %"] + (
                [q["ytd"]["label"]] if q_show_ytd else []
            )
            table_q_geography = _table(
                headers, geography_rows, "table-q-geography"
            )

        q_note = q.get("meta", {}).get("note_q4_weeks", "")

    q_product_section = ""
    if q_available and table_q_segments:
        q_product_section = f"""
  <h2>Revenue by product</h2>
  {table_q_segments}
  <div class="card"><div id="chart8"></div></div>
"""
    q_reportable_section = ""
    if q_available and table_q_geo:
        q_reportable_section = f"""
  <h2>Reportable segments</h2>
  {table_q_geo}
"""
    q_geography_section = ""
    if q_available and table_q_geography:
        q_geography_section = f"""
  <h2>Revenue by geography</h2>
  {table_q_geography}
  <div class="note">The geographic breakdown may exclude hedging/other items.</div>
"""

    # ---------- HTML ----------
    primary = company.colors.get("primary", "#175cd3")
    dark = company.colors.get("dark", "#1d1d1f")
    css = CSS.replace("__PRIMARY__", primary).replace("__DARK__", dark)
    plotly_js = get_plotlyjs()

    kpis = f"""
<div class="kpi-grid">
  <div class="kpi"><div class="label">Revenue {years[last]}</div><div class="value">{fmt_b(revenue[last])}</div><div class="delta">{fmt_signed(rev_growth[last], 1, "%")} vs prior year</div></div>
  <div class="kpi green"><div class="label">Net income {years[last]}</div><div class="value">{fmt_b(net[last])}</div><div class="delta">{fmt_signed(pct(net[last] - net[last-1], net[last-1]) if net[last] is not None and net[last-1] else None, 1, "%")} vs prior year</div></div>
  <div class="kpi green"><div class="label">Gross margin</div><div class="value">{fmt_pct(gross_margin[last])}</div><div class="delta">Operating margin {fmt_pct(op_margin[last])}</div></div>
  <div class="kpi green"><div class="label">Net margin</div><div class="value">{fmt_pct(net_margin[last])}</div><div class="delta">ROE {fmt_pct(roe[last])}</div></div>
  <div class="kpi"><div class="label">Diluted EPS</div><div class="value">{fmt_eps(eps[last])}</div><div class="delta">{fmt_signed(eps_growth[last], 1, "%")} vs prior year</div></div>
  <div class="kpi green"><div class="label">FCF {years[last]}</div><div class="value">{fmt_b(fcf[last])}</div><div class="delta">FCF margin {fmt_pct(fcf_margin[last])}</div></div>
  <div class="kpi green"><div class="label">Net cash {balance_date}</div><div class="value">{fmt_b(latest_net_cash)}</div><div class="delta">FY {years[last]}: {fmt_b(net_cash[last])} · debt {fmt_b(total_debt[last])}</div></div>
  <div class="kpi orange"><div class="label">Market cap</div><div class="value">{fmt_b(market_cap_current)}</div><div class="delta">{(pe_ttm_label + ' ' + fmt_x(pe_ttm, 1)) if pe_ttm else 'Price not available'}</div></div>
</div>
"""

    valuation_note = ""
    if price_value:
        market_section = ""
        if market:
            market_section = f"""
  <h2>Market estimates (third-party)</h2>
  {_table(["Metric", "Value"], market_rows(market), "table-market-estimates")}
  {market_note_html()}
"""
        valuation_rows = [
            ["Price", f"${price_value:,.2f}"],
            ["Date / source", f"{price.get('as_of','')} · {price.get('source','CSV')}"],
            ["Diluted shares", f"{shares_last/1e9:,.2f}B" if shares_last else "—"],
            ["Shares as of", shares_as_of],
            ["Market cap", fmt_b(market_cap_current)],
            ["Net cash " + balance_date, fmt_b(latest_net_cash)],
            ["Balance date", balance_date],
            ["Enterprise value (TTM)", fmt_b(ev_ttm)],
            [pe_ttm_label, fmt_x(pe_ttm, 1)],
        ]
        if ttm_net_result.basis == "TTM":
            valuation_rows.append(["P/E (FY)", fmt_x(pe_current, 1)])
        if ttm_net_result.basis == "TTM":
            valuation_rows.append(["EPS (TTM)", fmt_eps(ttm_eps)])
        valuation_rows += [
            ["EPS (FY)", fmt_eps(eps[last])],
            [ev_ebitda_ttm_label, fmt_x(ev_ebitda_ttm, 1)],
        ]
        if ev_basis == "TTM":
            valuation_rows.append(["EV/EBITDA (FY)", fmt_x(ev_ebitda, 1)])
        valuation_rows.append([fcf_yield_ttm_label, fmt_pct(fcf_yield_ttm)])
        if fcf_basis == "TTM":
            valuation_rows.append(["FCF yield (FY)", fmt_pct(fcf_yield)])
        valuation_rows.append(["Dividend yield", fmt_pct(div_yield)])

        valuation_note = f"""
  <h2>Market valuation</h2>
  <div class="kpi-grid">
    <div class="kpi"><div class="label">Current price</div><div class="value">${price_value:,.2f}</div><div class="delta">{escape(str(price.get('as_of','')))} · {escape(str(price.get('source','CSV')))}</div></div>
    <div class="kpi green"><div class="label">Market cap</div><div class="value">{fmt_b(market_cap_current)}</div><div class="delta">{f'{shares_last/1e9:,.2f}B' if shares_last else '—'} diluted shares as of {shares_as_of}</div></div>
    <div class="kpi green"><div class="label">{pe_ttm_label}</div><div class="value">{fmt_x(pe_ttm, 1)}</div><div class="delta">{pe_delta}</div></div>
    <div class="kpi green"><div class="label">{fcf_yield_ttm_label}</div><div class="value">{fmt_pct(fcf_yield_ttm)}</div><div class="delta">{fcf_delta}</div></div>
  </div>
  {_table(["Metric", "Value"], valuation_rows, "table-valuation")}
  <div class="note">Reference multiples, not investment advice. TTM is primary when a newer 10-Q exists; otherwise the FY basis is shown. Market cap uses price × diluted shares as of the stated date. Net cash uses the latest reported balance and equals cash + short-term investments + marketable securities (current and non-current) − total debt (current + non-current + commercial paper); strategic non-marketable investments are excluded.</div>
  {market_section}
"""
    else:
        valuation_note = (
            '<div class="note">No market price available. Run '
            f'<code>python -m mag7 price {escape(company.ticker)}</code> to update it.</div>'
        )

    q_section = ""
    if q_available:
        q_section = f"""
<!-- TAB: QUARTERLY -->
<div id="tab-quarter" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-quarter" aria-hidden="true">
  <h2>{escape(str(Q['latest_10q']['label']))} — quarter ended {escape(str(Q['latest_10q']['end']))}</h2>
  <div class="note">Source: 10-Q filed {escape(str(Q['latest_10q']['filed']))} (accession <code>{escape(str(Q['latest_10q']['accn']))}</code>). {escape(q_note)}</div>
  <div class="kpi-grid">
    <div class="kpi"><div class="label">Revenue {escape(str(Q['periods'][-1]['label']))}</div><div class="value">{fmt_b(Q['income']['revenue'][-1])}</div><div class="delta">{fmt_signed(pct(Q['income']['revenue'][-1] - Q['prior_year']['income']['revenue'], Q['prior_year']['income']['revenue']), 1, '%')} YoY</div></div>
    <div class="kpi green"><div class="label">Net income</div><div class="value">{fmt_b(Q['income']['net_income'][-1])}</div><div class="delta">{fmt_signed(pct(Q['income']['net_income'][-1] - Q['prior_year']['income']['net_income'], Q['prior_year']['income']['net_income']), 1, '%')} YoY</div></div>
    <div class="kpi green"><div class="label">Gross margin</div><div class="value">{fmt_pct(pct(Q['income']['gross_profit'][-1], Q['income']['revenue'][-1]))}</div><div class="delta">Operating margin {fmt_pct(pct(Q['income']['operating_income'][-1], Q['income']['revenue'][-1]))}</div></div>
    <div class="kpi green"><div class="label">Diluted EPS</div><div class="value">{fmt_eps(Q['income']['eps_diluted'][-1])}</div><div class="delta">{escape(str(Q['ytd']['label']))} {fmt_eps(Q['ytd_income']['eps_diluted'])}</div></div>
  </div>
  <div class="grid2" style="margin-top:16px">
    <div class="card"><div id="chart6"></div></div>
    <div class="card"><div id="chart7"></div></div>
  </div>
  <h2>Quarterly income statement (USD millions)</h2>
  {table_q_income}
  <h2>Balance sheet (USD millions)</h2>
  {table_q_balance}
  <h2>Cash flow statement (USD millions)</h2>
  {table_q_cashflow}
  {q_product_section}
  {q_reportable_section}
  {q_geography_section}
</div>
"""
    else:
        q_section = """
<div id="tab-quarter" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-quarter" aria-hidden="true">
  <div class="note">No normalized quarterly data for this company yet.</div>
</div>
"""

    body = f"""
<div class="wrap">
<header>
  <div>
    <div class="eyebrow">SEC XBRL · {escape(company.sector or 'Technology')}</div>
    <h1>{escape(company.name)} <span>{escape(company.ticker)} · {years[0]}–{years[last]}</span></h1>
    <p class="sub">Self-contained financial dashboard built from SEC 10-K/10-Q filings. Figures in USD; fiscal years ending in month {company.fiscal_year_end_month}.</p>
  </div>
  <div class="meta">
    <span class="pill">{escape(company.ticker)}</span>
    <span>CIK {escape(company.cik)}</span>
    <span>Data: SEC XBRL</span>
  </div>
</header>
{kpis}
<div class="tabs" role="tablist" aria-label="Dashboard sections">
  <button id="tabbtn-overview" class="tab-btn active" role="tab" aria-selected="true" aria-controls="tab-overview" onclick="showTab('overview', this)">📈 Overview</button>
  <button id="tabbtn-statements" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-statements" onclick="showTab('statements', this)">📋 Financial Statements</button>
  <button id="tabbtn-cashflow" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-cashflow" onclick="showTab('cashflow', this)">💵 Cash Flow</button>
  <button id="tabbtn-ratios" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-ratios" onclick="showTab('ratios', this)">📊 Ratios</button>
  <button id="tabbtn-segments" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-segments" onclick="showTab('segments', this)">🧩 Segments</button>
  <button id="tabbtn-quarter" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-quarter" onclick="showTab('quarter', this)">🗓️ Quarter</button>
  <button id="tabbtn-valuation" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-valuation" onclick="showTab('valuation', this)">💰 Valuation</button>
</div>

<div id="tab-overview" class="tab-content active" role="tabpanel" aria-labelledby="tabbtn-overview">
  <div class="grid2">
    <div class="card"><div id="chart1"></div></div>
    <div class="card"><div id="chart2"></div></div>
  </div>
  <div class="grid2" style="margin-top:14px">
    <div class="card"><div id="chart3"></div></div>
    <div class="card"><div id="chart4"></div></div>
  </div>
  <div class="card" style="margin-top:14px"><div id="chart5"></div></div>
</div>

<div id="tab-statements" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-statements" aria-hidden="true">
  <h2>Income statement (USD millions)</h2>
  {table_income}
  <h2>Balance sheet (USD millions)</h2>
  {table_balance}
</div>

<div id="tab-cashflow" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-cashflow" aria-hidden="true">
  <h2>Cash flow statement (USD millions)</h2>
  {table_cashflow}
</div>

<div id="tab-ratios" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-ratios" aria-hidden="true">
  <h2>Ratios and metrics</h2>
  {table_ratios}
</div>

<div id="tab-segments" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-segments" aria-hidden="true">
  <h2>Revenue by segment (USD millions)</h2>
  {table_segments}
  <div class="note">{escape(segments_note)}</div>
</div>

{q_section}

<div id="tab-valuation" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-valuation" aria-hidden="true">
  {valuation_note}
</div>

<footer>Independent analysis for educational purposes; not investment advice. Data: SEC XBRL. Generated by <code>mag7</code>.</footer>
</div>
"""

    charts_js = ""
    for key, fig in figs.items():
        charts_js += f"var {key} = {fig.to_json()};\n"
    plot_calls = "".join(
        f"Plotly.newPlot('{key}', {key}.data, {key}.layout, {{responsive: true}});\n"
        for key in figs
    )

    script = (
        "<script>\n"
        + charts_js
        + """
function showTab(id, btn) {
  document.querySelectorAll('.tab-content').forEach(el => {
    el.classList.remove('active');
    el.setAttribute('aria-hidden', 'true');
  });
  document.querySelectorAll('.tab-btn').forEach(el => {
    el.classList.remove('active');
    el.setAttribute('aria-selected', 'false');
  });
  var pane = document.getElementById('tab-' + id);
  pane.classList.add('active');
  pane.setAttribute('aria-hidden', 'false');
  btn.classList.add('active');
  btn.setAttribute('aria-selected', 'true');
  setTimeout(() => {
    pane.querySelectorAll('[id^="chart"]').forEach(el => {
      if (el.data) Plotly.Plots.resize(el);
    });
  }, 50);
}
document.querySelectorAll('.tab-btn').forEach(function (el, idx, all) {
  el.addEventListener('keydown', function (event) {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    var next = event.key === 'ArrowRight' ? (idx + 1) % all.length : (idx - 1 + all.length) % all.length;
    all[next].focus();
    all[next].click();
  });
});
"""
        + plot_calls
        + """
window.addEventListener('resize', () => {
  document.querySelectorAll('[id^="chart"]').forEach(el => {
    if (el.data) Plotly.Plots.resize(el);
  });
});
</script>
</body>
</html>
"""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(company.name)} ({escape(company.ticker)}) — Financial dashboard</title>
<script>{plotly_js}</script>
<style>{css}</style>
</head>
<body>
{body}
{script}
"""


def render(
    ticker: str,
    data_dir: Path | str | None = None,
    out_path: Path | str | None = None,
    price_path: Path | str | None = None,
) -> Path:
    company = get_company(ticker)
    data_dir = Path(data_dir) if data_dir else paths.DATA_DIR
    out_path = Path(out_path) if out_path else paths.dashboard_path(company.ticker)
    annual_path = data_dir / f"{company.ticker.lower()}_fy.json"
    quarters_path = data_dir / f"{company.ticker.lower()}_quarters.json"
    if not annual_path.exists():
        raise SystemExit(
            f"Missing {annual_path}. Run: python -m mag7 fetch {company.ticker} --refresh"
        )
    D = json.loads(annual_path.read_text(encoding="utf-8"))
    Q = (
        json.loads(quarters_path.read_text(encoding="utf-8"))
        if quarters_path.exists()
        else None
    )
    price = _load_price(Path(price_path) if price_path else paths.price_path(company.ticker))
    market_path = data_dir / f"{company.ticker.lower()}_market.json"
    market = (
        json.loads(market_path.read_text(encoding="utf-8"))
        if market_path.exists()
        else None
    )
    html = build_dashboard(D, Q, price, company, market=market)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    charts = html.count('id="chart')
    print(f"✅ Dashboard generated: {out_path}")
    print(f"📊 {charts} charts · {len(D['fiscal_years'])} fiscal years")
    print(f"📦 Size: {out_path.stat().st_size / 1e6:.1f} MB")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a generic company dashboard")
    parser.add_argument("ticker")
    parser.add_argument("--data-dir", type=Path, default=paths.DATA_DIR)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--price", type=Path, default=None)
    args = parser.parse_args(argv)
    render(args.ticker, args.data_dir, args.output, args.price)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
