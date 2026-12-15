#!/usr/bin/env python3
"""Self-contained Mag7 comparison dashboard.

The comparison is TTM-based and adds a qualitative layer (strengths,
weaknesses, risks, opportunities) plus dynamic interpretations of the metrics.
"""

from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path

import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from mag7 import paths
from mag7.analytics.compare import build_comparison
from mag7.analytics.metrics import fmt_b, fmt_pct, fmt_signed, fmt_x
from mag7.render.market import market_note_html


def _fmt_money(v) -> str:
    if v is None:
        return "—"
    if v < 0:
        return "-$" + fmt_b(-v)[1:]
    return fmt_b(v)


def _fmt_metric(company: dict, key: str, formatter) -> str:
    """Render a metric with its basis and, when TTM, its FY secondary."""
    primary = company.get(key)
    if primary is None:
        return "—"
    text = formatter(primary)
    if (company.get("metric_basis") or {}).get(key) == "FY":
        return f"{text} (FY)"
    secondary = company.get(key.replace("_ttm", "_fy"))
    if secondary is not None and secondary != primary:
        text += f" (FY {formatter(secondary)})"
    return text


CSS = """
:root {
  --primary: #7c3aed;
  --dark: #171a20;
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
  background: linear-gradient(180deg, #ffffff, var(--bg) 35%, var(--bg));
  min-height: 100vh;
}
.wrap { max-width: 1280px; margin: 0 auto; padding: 34px 22px 70px; }
header { display: flex; justify-content: space-between; align-items: flex-start; gap: 24px; flex-wrap: wrap; margin-bottom: 18px; }
.eyebrow { font-size: 11px; letter-spacing: .16em; text-transform: uppercase; color: var(--primary); font-weight: 800; }
h1 { font-size: clamp(30px, 4.2vw, 50px); line-height: 1.03; margin: 8px 0 6px; letter-spacing: -.035em; }
h1 span { color: var(--muted); font-weight: 600; font-size: .48em; display: block; margin-top: 6px; }
.sub { color: var(--muted); margin: 0; font-size: 14px; max-width: 820px; line-height: 1.55; }
.meta { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; font-size: 12px; color: var(--muted); }
.pill { border: 1px solid rgba(124,58,237,.35); background: rgba(124,58,237,.08); color: var(--primary); padding: 6px 11px; border-radius: 999px; font-weight: 700; font-size: 11px; }
.back { color: var(--primary); text-decoration: none; font-weight: 700; font-size: 13px; }
.back:hover { text-decoration: underline; }
.kpi-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 18px 0; }
.kpi { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px; box-shadow: 0 12px 30px rgba(16,24,40,.05); }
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
h2 { font-size: 21px; margin: 26px 0 12px; letter-spacing: -.015em; }
h3 { font-size: 16px; margin: 18px 0 10px; }
.grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.grid3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 12px; box-shadow: 0 12px 30px rgba(16,24,40,.04); }
.table-wrap { width: 100%; overflow-x: auto; margin-bottom: 18px; }
table.data-table { width: 100%; border-collapse: collapse; font-size: 12px; background: var(--card); border-radius: 10px; overflow: hidden; box-shadow: 0 8px 24px rgba(16,24,40,.04); }
table.data-table th { background: var(--dark); color: white; padding: 9px 7px; text-align: left; font-weight: 700; white-space: nowrap; }
table.data-table td { padding: 8px 7px; border-bottom: 1px solid #eef0f3; white-space: nowrap; }
table.data-table tr:hover { background: #f8fafc; }
table.data-table tr:last-child td { font-weight: 700; background: #f2f6fb; }
#table-matrix th, #table-matrix td { white-space: normal; vertical-align: top; }
#table-matrix td { min-width: 170px; line-height: 1.45; }
#table-matrix td:first-child, #table-matrix th:first-child { width: 70px; min-width: 70px; }
.note { background: #fff; border-left: 4px solid var(--primary); padding: 12px 14px; border-radius: 8px; color: #475467; font-size: 13px; margin: 14px 0; line-height: 1.55; }
.alert { background: #fff8f7; border-left: 4px solid var(--red); padding: 12px 14px; border-radius: 8px; color: #7a271a; font-size: 13px; margin: 14px 0; }
.company-card { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 18px; margin-bottom: 16px; box-shadow: 0 12px 30px rgba(16,24,40,.04); }
.company-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.company-title { font-size: 22px; font-weight: 800; margin: 0; }
.company-summary { color: var(--muted); font-size: 13px; line-height: 1.55; margin: 8px 0 12px; }
.company-metrics { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px; margin: 12px 0 16px; }
.mini { background: #f8fafc; border: 1px solid #eef1f4; border-radius: 10px; padding: 9px; }
.mini .label { color: var(--muted); font-size: 9px; font-weight: 800; letter-spacing: .05em; text-transform: uppercase; }
.mini .value { font-size: 15px; font-weight: 800; margin-top: 2px; }
.thesis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.thesis-box { border-radius: 10px; padding: 11px 12px; font-size: 12.5px; line-height: 1.5; }
.thesis-box h4 { margin: 0 0 5px; font-size: 12px; text-transform: uppercase; letter-spacing: .05em; }
.thesis-box ul { margin: 0; padding-left: 16px; }
.strengths { background: #f0fdf4; border: 1px solid #bbf7d0; }
.strengths h4 { color: var(--green); }
.weaknesses { background: #fef2f2; border: 1px solid #fecaca; }
.weaknesses h4 { color: var(--red); }
.risks { background: #fffbeb; border: 1px solid #fde68a; }
.risks h4 { color: var(--amber); }
.opportunities { background: #eff6ff; border: 1px solid #bfdbfe; }
.opportunities h4 { color: var(--blue); }
.read { background: #faf5ff; border-left: 4px solid var(--primary); padding: 10px 12px; border-radius: 8px; color: #4c1d95; font-size: 12.5px; margin-top: 12px; line-height: 1.5; }
footer { color: var(--muted); font-size: 12px; margin-top: 34px; border-top: 1px solid var(--line); padding-top: 14px; }
code { background: #eef2f6; padding: 1px 5px; border-radius: 4px; }
@media (max-width: 1000px) {
  .kpi-grid, .grid3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .company-metrics { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 700px) {
  .kpi-grid, .grid2, .grid3, .thesis { grid-template-columns: 1fr; }
  .company-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .meta { align-items: flex-start; }
}
"""


def _layout(title: str, height: int = 380) -> dict:
    return dict(
        title=dict(text=title, font=dict(size=14)),
        template="plotly_white",
        height=height,
        margin=dict(l=55, r=25, t=60, b=50),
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


def _top(companies: list[dict], key: str, n: int = 3, reverse: bool = True) -> list[dict]:
    items = [c for c in companies if c.get(key) is not None]
    return sorted(items, key=lambda c: c[key], reverse=reverse)[:n]


def _join(items: list[dict], key: str, formatter) -> str:
    return ", ".join(
        f"{escape(str(c['ticker']))} ({formatter(c[key])})" for c in items
    )


def _company_read(c: dict) -> str:
    parts = [
        f"Grows {fmt_pct(c['growth_q'])} in the latest quarter with an operating margin of "
        f"{fmt_pct(c['operating_margin'])} and a Rule of 40 of {fmt_pct(c['rule40'])}."
    ]
    if c.get("fcf_ttm") is not None:
        if c["fcf_ttm"] < 0:
            parts.append(
                f"TTM FCF is negative ({_fmt_money(c['fcf_ttm'])}): capex exceeds operating cash flow."
            )
        else:
            parts.append(
                f"Generates {_fmt_money(c['fcf_ttm'])} of TTM FCF (margin {fmt_pct(c['fcf_margin'])}, "
                f"conversion {fmt_pct(c['fcf_conversion'])})."
            )
    if c.get("net_cash") is not None:
        if c["net_cash"] >= 0:
            parts.append(f"Ends with net cash of {_fmt_money(c['net_cash'])}.")
        else:
            parts.append(f"Ends with net debt of {_fmt_money(-c['net_cash'])}.")
    if c.get("pe_ttm") is not None:
        parts.append(
            f"P/E (TTM) {fmt_x(c['pe_ttm'], 1)} and FCF yield (TTM) {fmt_pct(c['fcf_yield_ttm'])}."
        )
    return " ".join(parts)


def build_html(report: dict) -> str:
    companies = report["companies"]
    combined = report["combined"]
    tickers = [c["ticker"] for c in companies]
    names = [c["name"] for c in companies]
    colors = [c["color"] for c in companies]

    figs: dict[str, go.Figure] = {}

    # 1. Revenue TTM
    f = go.Figure(
        go.Bar(
            x=tickers,
            y=[(c["revenue"] or 0) / 1e9 for c in companies],
            marker_color=colors,
            text=[_fmt_money(c["revenue"]) for c in companies],
            textposition="outside",
            customdata=names,
            hovertemplate="%{customdata}<br>Revenue TTM: %{text}<extra></extra>",
        )
    )
    f.update_layout(**_layout("Revenue TTM (USD B)"))
    f.update_yaxes(tickprefix="$", ticksuffix="B")
    figs["chart1"] = f

    # 2. Growth vs operating margin
    label_positions = {
        "NVDA": "top left",
        "AAPL": "bottom center",
        "MSFT": "top center",
        "GOOGL": "top left",
        "AMZN": "top center",
        "META": "top right",
        "TSLA": "top center",
    }
    f = go.Figure(
        go.Scatter(
            x=[c["growth_q"] for c in companies],
            y=[c["operating_margin"] for c in companies],
            mode="markers+text",
            text=tickers,
            textposition=[label_positions.get(c["ticker"], "top center") for c in companies],
            marker=dict(size=16, color=colors, line=dict(color="white", width=2)),
            customdata=names,
            hovertemplate=(
                "%{customdata}<br>Quarterly growth: %{x:.1f}%"
                "<br>Operating margin: %{y:.1f}%<extra></extra>"
            ),
        )
    )
    f.update_layout(**_layout("Growth vs Operating Margin"))
    f.update_xaxes(title_text="Quarterly revenue growth (%)", ticksuffix="%")
    f.update_yaxes(title_text="Operating margin TTM (%)", ticksuffix="%")
    figs["chart2"] = f

    # 3. Margins
    f = go.Figure()
    for name, key, color in [
        ("Gross margin", "gross_margin", "#7c3aed"),
        ("Operating margin", "operating_margin", "#175cd3"),
        ("Net margin", "net_margin", "#067647"),
    ]:
        f.add_trace(
            go.Bar(x=tickers, y=[c.get(key) for c in companies], name=name, marker_color=color)
        )
    f.update_layout(**_layout("Margins TTM"), barmode="group")
    f.update_yaxes(ticksuffix="%")
    figs["chart3"] = f

    # 4. FCF TTM
    f = go.Figure(
        go.Bar(
            x=tickers,
            y=[(c["fcf_ttm"] or 0) / 1e9 for c in companies],
            marker_color=["#067647" if (c["fcf_ttm"] or 0) >= 0 else "#b42318" for c in companies],
            text=[_fmt_money(c["fcf_ttm"]) for c in companies],
            textposition="outside",
        )
    )
    f.update_layout(**_layout("Free Cash Flow TTM (USD B)"))
    f.update_yaxes(tickprefix="$", ticksuffix="B")
    figs["chart4"] = f

    # 5. Net cash
    f = go.Figure(
        go.Bar(
            x=tickers,
            y=[(c["net_cash"] or 0) / 1e9 for c in companies],
            marker_color=["#067647" if (c["net_cash"] or 0) >= 0 else "#b42318" for c in companies],
            text=[_fmt_money(c["net_cash"]) for c in companies],
            textposition="outside",
        )
    )
    f.update_layout(**_layout("Net Cash / (Net Debt) (USD B)"))
    f.update_yaxes(tickprefix="$", ticksuffix="B")
    figs["chart5"] = f

    # 6. ROE / ROIC
    f = go.Figure()
    f.add_trace(
        go.Bar(x=tickers, y=[c.get("roe") for c in companies], name="ROE", marker_color="#175cd3")
    )
    f.add_trace(
        go.Bar(x=tickers, y=[c.get("roic_gross_capital") for c in companies], name="ROIC (comparison, gross capital)", marker_color="#7c3aed")
    )
    f.update_layout(**_layout("ROE vs ROIC (comparison, gross capital)"), barmode="group")
    f.update_yaxes(ticksuffix="%")
    figs["chart6"] = f

    # 7. P/E
    pe_companies = [c for c in companies if c.get("pe_ttm") is not None and c["pe_ttm"] > 0]
    pe_companies.sort(key=lambda c: c["pe_ttm"], reverse=True)
    f = go.Figure(
        go.Bar(
            x=[c["ticker"] for c in pe_companies],
            y=[c["pe_ttm"] for c in pe_companies],
            marker_color=[c["color"] for c in pe_companies],
            text=[fmt_x(c["pe_ttm"], 1) for c in pe_companies],
            textposition="outside",
        )
    )
    f.update_layout(**_layout("P/E (TTM)"))
    f.update_yaxes(ticksuffix="x")
    figs["chart7"] = f

    # 8. EV/EBITDA
    ev_companies = [c for c in companies if c.get("ev_ebitda_ttm") is not None and c["ev_ebitda_ttm"] > 0]
    ev_companies.sort(key=lambda c: c["ev_ebitda_ttm"], reverse=True)
    f = go.Figure(
        go.Bar(
            x=[c["ticker"] for c in ev_companies],
            y=[c["ev_ebitda_ttm"] for c in ev_companies],
            marker_color=[c["color"] for c in ev_companies],
            text=[fmt_x(c["ev_ebitda_ttm"], 1) for c in ev_companies],
            textposition="outside",
        )
    )
    f.update_layout(**_layout("EV/EBITDA (TTM)"))
    f.update_yaxes(ticksuffix="x")
    figs["chart8"] = f

    # 9. FCF yield
    f = go.Figure(
        go.Bar(
            x=tickers,
            y=[c.get("fcf_yield_ttm") for c in companies],
            marker_color=colors,
            text=[fmt_pct(c.get("fcf_yield_ttm")) for c in companies],
            textposition="outside",
        )
    )
    f.update_layout(**_layout("FCF yield (TTM)"))
    f.update_yaxes(ticksuffix="%")
    figs["chart9"] = f

    # 10. Rule of 40
    rule = [c for c in companies if c.get("rule40") is not None]
    rule.sort(key=lambda c: c["rule40"], reverse=True)
    f = go.Figure(
        go.Bar(
            x=[c["ticker"] for c in rule],
            y=[c["rule40"] for c in rule],
            marker_color=[c["color"] for c in rule],
            text=[fmt_pct(c["rule40"]) for c in rule],
            textposition="outside",
        )
    )
    f.add_hline(y=40, line_dash="dash", line_color="#b42318", annotation_text="Rule of 40")
    f.update_layout(**_layout("Rule of 40 = Growth + FCF Margin"))
    f.update_yaxes(ticksuffix="%")
    figs["chart10"] = f

    # Master table
    master_rows = []
    for c in companies:
        master_rows.append(
            [
                c["ticker"],
                _fmt_money(c["revenue"]),
                fmt_signed(c["growth_q"], 1, "%"),
                fmt_pct(c["gross_margin"]),
                fmt_pct(c["operating_margin"]),
                fmt_pct(c["net_margin"]),
                _fmt_money(c["fcf_ttm"]),
                fmt_pct(c["fcf_margin"]),
                fmt_pct(c["roe"]),
                fmt_pct(c["roic_gross_capital"]),
                _fmt_money(c["net_cash"]),
                _fmt_metric(c, "pe_ttm", lambda v: fmt_x(v, 1)),
                _fmt_metric(c, "ev_ebitda_ttm", lambda v: fmt_x(v, 1)),
                _fmt_metric(c, "fcf_yield_ttm", fmt_pct),
                fmt_pct(c["rule40"]),
            ]
        )
    table_master = _table(
        [
            "Ticker",
            "Revenue TTM",
            "Qtr growth",
            "Gross margin",
            "Op. margin",
            "Net margin",
            "FCF (TTM)",
            "FCF margin",
            "ROE",
            "ROIC (comparison, gross capital)",
            "Net cash",
            "P/E (TTM)",
            "EV/EBITDA (TTM)",
            "FCF yield (TTM)",
            "Rule of 40",
        ],
        master_rows,
        "table-master",
    )

    valuation_rows = []
    for c in companies:
        valuation_rows.append(
            [
                c["ticker"],
                f"${c['price']:,.2f}" if c.get("price") else "—",
                c.get("price_date", ""),
                _fmt_money(c["market_cap"]),
                _fmt_metric(c, "pe_ttm", lambda v: fmt_x(v, 1)),
                _fmt_metric(c, "ev_ebitda_ttm", lambda v: fmt_x(v, 1)),
                _fmt_metric(c, "fcf_yield_ttm", fmt_pct),
                fmt_pct(c["dividend_yield"]),
                fmt_pct(c["net_cash_to_market_cap"]),
            ]
        )
    table_valuation = _table(
        ["Ticker", "Price", "Date", "Market cap", "P/E (TTM)", "EV/EBITDA (TTM)", "FCF yield (TTM)", "Div. yield", "Net cash / cap"],
        valuation_rows,
        "table-valuation",
    )

    market_rows = []
    for c in companies:
        m = c.get("market") or {}
        median_years = m.get("pe_median_years_used")
        median_text = fmt_x(m.get("pe_median_5y"), 1)
        if m.get("pe_median_5y") is not None and median_years:
            median_text += f" ({median_years}y)"
        market_rows.append(
            [
                c["ticker"],
                fmt_x(m.get("forward_pe"), 1),
                m.get("forward_fy") or "—",
                median_text,
                fmt_signed(m.get("ytd_return_pct"), 1, "%"),
                m.get("as_of") or "—",
            ]
        )
    table_market = _table(
        [
            "Ticker",
            "Forward P/E",
            "Forward FY",
            "5Y median P/E",
            "YTD price return",
            "Price as of",
        ],
        market_rows,
        "table-market-estimates",
    )

    basis_rows = [
        [
            c["ticker"],
            c["annual_latest"],
            c.get("quarter_latest") or "—",
            c["ttm_window"],
            c["balance_date"],
            c.get("shares_as_of", "—"),
            ", ".join(c.get("fallback_metrics") or []) or "—",
        ]
        for c in companies
    ]
    table_basis = _table(
        [
            "Ticker",
            "Latest 10-K",
            "Latest 10-Q",
            "TTM basis",
            "Balance date",
            "Shares as of",
            "FY fallbacks",
        ],
        basis_rows,
        "table-basis",
    )

    # Conclusion matrix: first bullet of each qualitative list.
    matrix_rows = []
    for c in companies:
        matrix_rows.append(
            [
                c["ticker"],
                (c.get("strengths") or ["—"])[0],
                (c.get("weaknesses") or ["—"])[0],
                (c.get("risks") or ["—"])[0],
                (c.get("opportunities") or ["—"])[0],
            ]
        )
    table_matrix = _table(
        ["Ticker", "Main strength", "Main weakness", "Key risk", "Key opportunity"],
        matrix_rows,
        "table-matrix",
    )

    # Company cards
    cards = []
    for c in companies:
        def bullets(items):
            return "".join(f"<li>{escape(str(item))}</li>" for item in items) or "<li>—</li>"

        cards.append(
            f"""
<div class="company-card">
  <div class="company-head">
    <div>
      <div class="eyebrow">{escape(c['ticker'])} · {escape(c.get('sector') or '')}</div>
      <h3 class="company-title">{escape(c['name'])}</h3>
    </div>
    <div class="meta"><span class="pill">{escape(c['ticker'])}</span><span>Balance: {escape(str(c['balance_date']))}</span></div>
  </div>
  <p class="company-summary">{escape(c.get('summary') or '')}</p>
  <div class="company-metrics">
    <div class="mini"><div class="label">Revenue TTM</div><div class="value">{_fmt_money(c['revenue'])}</div></div>
    <div class="mini"><div class="label">Qtr growth</div><div class="value">{fmt_signed(c['growth_q'], 1, '%')}</div></div>
    <div class="mini"><div class="label">Op. margin</div><div class="value">{fmt_pct(c['operating_margin'])}</div></div>
    <div class="mini"><div class="label">FCF (TTM)</div><div class="value">{_fmt_money(c['fcf_ttm'])}</div></div>
    <div class="mini"><div class="label">Net cash</div><div class="value">{_fmt_money(c['net_cash'])}</div></div>
    <div class="mini"><div class="label">P/E (TTM)</div><div class="value">{fmt_x(c['pe_ttm'], 1)}</div></div>
  </div>
  <div class="thesis">
    <div class="thesis-box strengths"><h4>Strengths</h4><ul>{bullets(c.get('strengths') or [])}</ul></div>
    <div class="thesis-box weaknesses"><h4>Weaknesses</h4><ul>{bullets(c.get('weaknesses') or [])}</ul></div>
    <div class="thesis-box risks"><h4>Risks</h4><ul>{bullets(c.get('risks') or [])}</ul></div>
    <div class="thesis-box opportunities"><h4>Opportunities</h4><ul>{bullets(c.get('opportunities') or [])}</ul></div>
  </div>
  <div class="read"><b>Read:</b> {escape(_company_read(c))}</div>
</div>
"""
        )

    # Dynamic conclusions
    top_rev = _top(companies, "revenue")
    top_growth = _top(companies, "growth_q")
    low_growth = _top(companies, "growth_q", n=1, reverse=False)
    top_op = _top(companies, "operating_margin")
    top_fcf = _top(companies, "fcf_ttm")
    top_fcf_yield = _top(companies, "fcf_yield_ttm")
    top_roic = _top(companies, "roic_gross_capital")
    top_rule = _top(companies, "rule40")
    top_pe = _top([c for c in companies if (c.get("pe_ttm") or 0) > 0], "pe_ttm")
    low_pe = _top([c for c in companies if (c.get("pe_ttm") or 0) > 0], "pe_ttm", n=3, reverse=False)
    net_cash_pos = [c for c in companies if (c.get("net_cash") or 0) > 0]
    net_cash_neg = [c for c in companies if (c.get("net_cash") or 0) < 0]
    fcf_neg = [c for c in companies if (c.get("fcf_ttm") or 0) < 0]
    rule_above = [c for c in companies if (c.get("rule40") or 0) >= 40]
    revenue_total = combined.get("revenue") or 0
    top3_share = (
        sum((c["revenue"] or 0) for c in top_rev) / revenue_total * 100
        if revenue_total
        else None
    )
    low = low_growth[0]
    low_delta = low.get("growth_q") or 0
    low_verb = "cae" if low_delta < 0 else "crece"
    low_value = fmt_pct(abs(low_delta))
    if len(rule_above) == 1:
        rule_text = f"{rule_above[0]['ticker']} exceeds 40"
    elif rule_above:
        rule_text = f"{' y '.join(c['ticker'] for c in rule_above)} exceed 40"
    else:
        rule_text = "no company exceeds 40"

    conclusions = f"""
<h2>Cross-company read</h2>
<div class="note">
  <b>Scale:</b> {_join(top_rev, 'revenue', _fmt_money)} account for
  {fmt_pct(top3_share)} of combined TTM revenue.
</div>
<div class="note">
  <b>Growth:</b> {_join(top_growth, 'growth_q', lambda v: fmt_signed(v, 1, '%'))}.
  At the other end, {low['ticker']} {low_verb} {low_value}.
</div>
<div class="note">
  <b>Profitability:</b> the best operating margins are {_join(top_op, 'operating_margin', fmt_pct)}.
  On ROIC (comparison, gross capital), the leaders are {_join(top_roic, 'roic_gross_capital', fmt_pct)}. ROIC (comparison, gross capital) uses
  equity + total debt, without netting cash, so that cash-rich companies do not
  appear artificially above the rest.
</div>
<div class="note">
  <b>Cash generation:</b> {_join(top_fcf, 'fcf_ttm', _fmt_money)} lead TTM FCF.
  {'Negative FCF at ' + ', '.join(c['ticker'] for c in fcf_neg) + '.' if fcf_neg else 'All companies generate positive FCF.'}
  The highest FCF yields are {_join(top_fcf_yield, 'fcf_yield_ttm', fmt_pct)}.
</div>
<div class="note">
  <b>Balance sheet:</b> with net cash: {', '.join(c['ticker'] for c in net_cash_pos) or 'none'}.
  With net debt: {', '.join(c['ticker'] for c in net_cash_neg) or 'none'}.
</div>
<div class="note">
  <b>Valuation:</b> the most demanding P/Es are {_join(top_pe, 'pe_ttm', lambda v: fmt_x(v, 1))}.
  The lowest are {_join(low_pe, 'pe_ttm', lambda v: fmt_x(v, 1))}. Multiples are not adjusted
  for growth or extraordinary items.
</div>
<div class="note">
  <b>Rule of 40:</b> {rule_text}.
  The full ranking is in the Conclusions tab.
</div>
<div class="alert">
  <b>Portfolio implication:</b> companies with net cash and positive FCF can fund capex
  and AI without dilution; those with net debt or negative FCF are more sensitive to rates and to
  investment discipline. NVDA's extreme growth and MSFT/META margins contrast with pressure on
  TSLA margins and AMZN capex. Valuation should be read together with balance-sheet quality and
  cash conversion, not in isolation.
</div>
"""

    methodology = "".join(f"<li>{escape(item)}</li>" for item in report.get("methodology", []))

    body = f"""
<div class="wrap">
<header>
  <div>
    <div class="eyebrow">SEC XBRL · TTM · Seven companies</div>
    <h1>Mag7 Comparison <span>TTM · growth, margins, cash, valuation and thesis</span></h1>
    <p class="sub">{escape(report.get('as_of_note', ''))}</p>
  </div>
  <div class="meta">
    <span class="pill">MAG7</span>
    <a class="back" href="index.html">← Back to landing page</a>
    <span>Data: SEC XBRL · Nasdaq prices</span>
  </div>
</header>

<div class="kpi-grid">
  <div class="kpi"><div class="label">Combined TTM revenue</div><div class="value">{_fmt_money(combined.get('revenue'))}</div><div class="delta">{combined.get('companies')} companies</div></div>
  <div class="kpi green"><div class="label">Combined TTM net income</div><div class="value">{_fmt_money(combined.get('net_income'))}</div><div class="delta">Simple sum, no eliminations</div></div>
  <div class="kpi green"><div class="label">Combined TTM FCF</div><div class="value">{_fmt_money(combined.get('fcf_ttm'))}</div><div class="delta">CFO − capex</div></div>
  <div class="kpi"><div class="label">Median growth</div><div class="value">{fmt_pct(combined.get('median_growth'))}</div><div class="delta">Latest quarter YoY</div></div>
  <div class="kpi orange"><div class="label">Median P/E (TTM)</div><div class="value">{fmt_x(combined.get('median_pe_ttm'), 1)}</div><div class="delta">TTM · reference</div></div>
  <div class="kpi"><div class="label">Net cash</div><div class="value">{combined.get('net_cash_positive')} / 7</div><div class="delta">{combined.get('net_cash_negative')} with net debt</div></div>
</div>

<div class="tabs" role="tablist" aria-label="Comparison sections">
  <button id="tabbtn-overview" class="tab-btn active" role="tab" aria-selected="true" aria-controls="tab-overview" onclick="showTab('overview', this)">📈 Overview</button>
  <button id="tabbtn-table" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-table" onclick="showTab('table', this)">📋 Comparison table</button>
  <button id="tabbtn-margins" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-margins" onclick="showTab('margins', this)">📊 Growth and margins</button>
  <button id="tabbtn-cash" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-cash" onclick="showTab('cash', this)">💵 Cash and balance sheet</button>
  <button id="tabbtn-valuation" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-valuation" onclick="showTab('valuation', this)">💰 Valuation</button>
  <button id="tabbtn-thesis" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-thesis" onclick="showTab('thesis', this)">🧭 Strengths and risks</button>
  <button id="tabbtn-conclusions" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-conclusions" onclick="showTab('conclusions', this)">📌 Conclusions</button>
</div>

<div id="tab-overview" class="tab-content active" role="tabpanel" aria-labelledby="tabbtn-overview">
  <div class="grid2">
    <div class="card"><div class="plot" data-fig="chart1"></div></div>
    <div class="card"><div class="plot" data-fig="chart2"></div></div>
  </div>
  <div class="grid2" style="margin-top:14px">
    <div class="card"><div class="plot" data-fig="chart3"></div></div>
    <div class="card"><div class="plot" data-fig="chart4"></div></div>
  </div>
</div>

<div id="tab-table" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-table" aria-hidden="true">
  <h2>TTM comparison</h2>
  {table_master}
  <h2>Time basis by company</h2>
  {table_basis}
  <div class="note">Close dates are not identical. The table normalizes to TTM, but does not remove extraordinary items or fiscal-calendar differences.</div>
</div>

<div id="tab-margins" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-margins" aria-hidden="true">
  <div class="grid2">
    <div class="card"><div class="plot" data-fig="chart3"></div></div>
    <div class="card"><div class="plot" data-fig="chart10"></div></div>
  </div>
  <div class="card" style="margin-top:14px"><div class="plot" data-fig="chart2"></div></div>
  <div class="note">Rule of 40 = latest-quarter revenue growth + TTM FCF margin. A value above 40 indicates a healthy balance between growth and cash.</div>
</div>

<div id="tab-cash" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-cash" aria-hidden="true">
  <div class="grid2">
    <div class="card"><div class="plot" data-fig="chart5"></div></div>
    <div class="card"><div class="plot" data-fig="chart6"></div></div>
  </div>
  <div class="card" style="margin-top:14px"><div class="plot" data-fig="chart4"></div></div>
  <div class="note">Net cash = cash + short-term investments + marketable securities (current and non-current) − total financial debt (current + non-current + commercial paper). Strategic non-marketable investments are excluded. Negative FCF does not necessarily imply a fragile balance sheet if the company has net cash and access to financing. ROIC (comparison, gross capital) is calculated on gross capital (equity + debt) and shown for reference.</div>
</div>

<div id="tab-valuation" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-valuation" aria-hidden="true">
  <div class="grid2">
    <div class="card"><div class="plot" data-fig="chart7"></div></div>
    <div class="card"><div class="plot" data-fig="chart8"></div></div>
  </div>
  <div class="grid2" style="margin-top:14px">
    <div class="card"><div class="plot" data-fig="chart9"></div></div>
    <div class="card"><div class="plot" data-fig="chart10"></div></div>
  </div>
  <h2>Valuation detail</h2>
  {table_valuation}
  <div class="note">Market cap = price × diluted shares from the latest report. P/E (TTM) and EV/EBITDA (TTM) use TTM earnings; they do not adjust for growth, buybacks or extraordinary items.</div>
  <h2>Market estimates (third-party)</h2>
  {table_market}
  <div class="note">Market snapshots fetched {escape(max((c.get("market") or {}).get("fetched_at") or "" for c in companies) or "—")}; price as-of per row.</div>
  {market_note_html()}
</div>

<div id="tab-thesis" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-thesis" aria-hidden="true">
  <h2>Strengths, weaknesses, risks and opportunities</h2>
  {''.join(cards)}
</div>

<div id="tab-conclusions" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-conclusions" aria-hidden="true">
  {conclusions}
  <h2>Conclusion matrix</h2>
  {table_matrix}
  <h2>Methodology and limits</h2>
  <div class="note"><ul>{methodology}</ul></div>
  <div class="alert">Independent analysis for educational purposes; not investment advice. Multiples and TTM figures are references and may change with the next quarterly report.</div>
</div>

<footer>Data: SEC XBRL and Nasdaq · TTM as of the latest available report · Generated by <code>mag7</code>.</footer>
</div>
"""

    charts_js = ""
    for key, fig in figs.items():
        charts_js += f"var {key} = {fig.to_json()};\n"
    figures_map = ", ".join(f"{key}: {key}" for key in figs)

    script = (
        "<script>\n"
        + charts_js
        + f"""
var FIGURES = {{{figures_map}}};
function mountPlot(el) {{
  if (!el || el.dataset.mounted === '1') return;
  var fig = FIGURES[el.dataset.fig];
  if (!fig) return;
  Plotly.newPlot(el, fig.data, fig.layout, {{responsive: true, displaylogo: false}});
  el.dataset.mounted = '1';
}}
function mountVisible(root) {{
  (root || document).querySelectorAll('.tab-content.active .plot').forEach(mountPlot);
}}
function showTab(id, btn) {{
  document.querySelectorAll('.tab-content').forEach(el => {{
    el.classList.remove('active');
    el.setAttribute('aria-hidden', 'true');
  }});
  document.querySelectorAll('.tab-btn').forEach(el => {{
    el.classList.remove('active');
    el.setAttribute('aria-selected', 'false');
  }});
  var pane = document.getElementById('tab-' + id);
  pane.classList.add('active');
  pane.setAttribute('aria-hidden', 'false');
  btn.classList.add('active');
  btn.setAttribute('aria-selected', 'true');
  mountVisible(pane);
  setTimeout(function () {{
    pane.querySelectorAll('.plot').forEach(function (el) {{
      if (el.data) Plotly.Plots.resize(el);
    }});
  }}, 30);
}}
document.querySelectorAll('.tab-btn').forEach(function (el, idx, all) {{
  el.addEventListener('keydown', function (event) {{
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    var next = event.key === 'ArrowRight' ? (idx + 1) % all.length : (idx - 1 + all.length) % all.length;
    all[next].focus();
    all[next].click();
  }});
}});
mountVisible(document);
window.addEventListener('resize', function () {{
  document.querySelectorAll('.plot').forEach(function (el) {{
    if (el.data) Plotly.Plots.resize(el);
  }});
}});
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
<title>Mag7 Comparison — TTM</title>
<script>{get_plotlyjs()}</script>
<style>{CSS}</style>
</head>
<body>
{body}
{script}
"""


def render(out_path: Path | str | None = None, write_data: bool = True) -> Path:
    report = build_comparison()
    out_path = Path(out_path) if out_path else paths.comparison_dashboard_path()
    if write_data:
        data_path = paths.comparison_data_path()
        data_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    html = build_html(report)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(f"✅ Comparison generated: {out_path}")
    print(f"📊 {len(report['companies'])} companies · TTM")
    print(f"📦 Size: {out_path.stat().st_size / 1e6:.1f} MB")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the Mag7 comparison")
    parser.add_argument("--output", type=Path, default=paths.comparison_dashboard_path())
    args = parser.parse_args(argv)
    render(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
