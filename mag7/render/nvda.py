#!/usr/bin/env python3
"""Self-contained NVIDIA (NVDA) dashboard renderer.

The renderer keeps the Phase 1 presentation exactly as published while the
data pipeline moves to the ``mag7`` package. It is the reference tenant for
Phase 3 (multi-company).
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
from mag7.analytics.company_metrics import latest_shares, last_value
from mag7.analytics.metrics import (
    cagr,
    fmt_b,
    fmt_days,
    fmt_eps,
    fmt_m,
    fmt_num,
    fmt_pct,
    fmt_price,
    fmt_signed,
    fmt_x,
    pct,
    safe_add,
    safe_div,
    safe_sub,
    yoy,
)

NV_GREEN = "#76b900"
NV_DARK = "#1b5e20"
NV_RED = "#c62828"
NV_BLUE = "#1565c0"
NV_ORANGE = "#ef6c00"
NV_PURPLE = "#6a1b9a"
NV_GRAY = "#607d8b"


def build_dashboard(
    D: dict,
    Q: dict | None = None,
    price_path: Path | str | None = None,
) -> str:
    """Build the full self-contained HTML from normalized datasets."""
    YEARS = D["fiscal_years"]
    N = len(YEARS)
    TAX = D["meta"].get("tax_rate_statutory", 0.21)
    RF, ERP, BETA = 0.045, 0.055, 1.7
    KE = RF + BETA * ERP
    price_path = Path(price_path) if price_path else paths.price_path("NVDA")
    def arr(block: str, key: str) -> list[float | None]:
        return D[block][key]



    # ---------- Base data ----------
    revenue = arr("income", "revenue")
    cogs = arr("income", "cost_of_revenue")
    gross = arr("income", "gross_profit")
    opex = arr("income", "operating_expenses")
    rd = arr("income", "research_development")
    sga = arr("income", "selling_general_admin")
    ebit = arr("income", "operating_income")
    nonop = arr("income", "nonoperating_income")
    interest = arr("income", "interest_expense")
    pretax = arr("income", "pretax_income")
    tax = arr("income", "income_tax")
    net = arr("income", "net_income")
    eps = arr("income", "eps_diluted")

    cash = arr("balance", "cash")
    mkt_cur = arr("balance", "marketable_securities_current")
    ar = arr("balance", "accounts_receivable")
    inventory = arr("balance", "inventory")
    other_ca = arr("balance", "other_current_assets")
    current_assets = arr("balance", "current_assets")
    ppe = arr("balance", "ppe")
    goodwill = arr("balance", "goodwill")
    intangibles = arr("balance", "intangibles")
    other_nca = arr("balance", "other_noncurrent_assets")
    total_assets = arr("balance", "total_assets")
    ap = arr("balance", "accounts_payable")
    accrued = arr("balance", "accrued_liabilities")
    debt_cur = arr("balance", "debt_current")
    other_cl = arr("balance", "other_current_liabilities")
    current_liabilities = arr("balance", "current_liabilities")
    debt_ncur = arr("balance", "debt_noncurrent")
    other_ncl = arr("balance", "other_noncurrent_liabilities")
    total_liabilities = arr("balance", "total_liabilities")
    equity = arr("balance", "equity")
    retained = arr("balance", "retained_earnings")

    components = D.get("balance_components", {})
    operating_lease_assets = components.get("operating_lease_assets", [None] * N)
    deferred_tax_assets = components.get("deferred_tax_assets", [None] * N)
    non_marketable_equity = components.get("non_marketable_equity", [None] * N)
    other_assets_tag = components.get("other_assets", [None] * N)
    component_treatment = components.get(
        "non_marketable_equity_treatment", ["included"] * N
    )
    operating_lease_liab = components.get("operating_lease_liabilities", [None] * N)
    other_liab_tag = components.get("other_liabilities_noncurrent", [None] * N)

    cfo = arr("cashflow", "cfo")
    capex = arr("cashflow", "capex")
    cfi = arr("cashflow", "cfi")
    cff = arr("cashflow", "cff")
    dividends = arr("cashflow", "dividends")
    buybacks = arr("cashflow", "buybacks")
    da = arr("cashflow", "depreciation_amortization")
    sbc = arr("cashflow", "share_based_comp")

    market_cap = arr("meta", "market_cap")
    market_cap_source = D["meta"].get("market_cap_source", "")
    debt_average = arr("meta", "debt_average")
    shares = arr("meta", "shares_outstanding")
    shares_diluted = arr("meta", "shares_diluted")
    q_end = (Q.get("latest_10q") or {}).get("end") if Q else None
    current_shares = latest_shares(
        shares_diluted[-1],
        last_value((Q or {}).get("income", {}).get("shares_diluted", [])),
        D["fiscal_year_ends"][-1],
        q_end,
    )

    SEGMENT_LABELS = [
        "Data Center",
        "Gaming",
        "Professional Visualization",
        "Automotive",
        "OEM & Other",
    ]
    SEGMENT_COLORS = {
        "Data Center": NV_GREEN,
        "Gaming": NV_BLUE,
        "Professional Visualization": NV_ORANGE,
        "Automotive": NV_PURPLE,
        "OEM & Other": NV_GRAY,
    }
    segments = {label: D["segments"].get(label, [None] * N) for label in SEGMENT_LABELS}

    # ---------- Derived metrics ----------
    ebitda = [safe_add(e, d) for e, d in zip(ebit, da)]
    total_debt = [safe_add(a, b) for a, b in zip(debt_cur, debt_ncur)]
    cash_sec = [safe_add(c, m) for c, m in zip(cash, mkt_cur)]
    net_debt = [safe_sub(d, cs) for d, cs in zip(total_debt, cash_sec)]
    net_cash = [safe_sub(cs, d) for d, cs in zip(total_debt, cash_sec)]
    fcf = [safe_sub(o, c) for o, c in zip(cfo, capex)]
    market_value = [m if m is not None else e for m, e in zip(market_cap, equity)]
    avg_debt = [d if d is not None else t for d, t in zip(debt_average, total_debt)]

    # ---------- Market price ----------
    current_price = None
    price_date = ""
    price_source = ""
    if price_path.exists():
        with price_path.open(newline="", encoding="utf-8") as handle:
            row = next(csv.DictReader(handle), None)
        if row and row.get("price"):
            try:
                current_price = float(row["price"])
                price_date = row.get("as_of", "")
                price_source = row.get("source", "CSV")
            except ValueError:
                current_price = None
    if current_price is None:
        current_price = safe_div(market_value[-1], shares_diluted[-1])
        price_date = "implied"
        price_source = "EntityPublicFloat / diluted shares (stale)"
    current_market_cap = (
        current_price * current_shares
        if current_price is not None and current_shares
        else None
    )

    nopat = [e * (1 - TAX) if e is not None else None for e in ebit]
    invested_capital = [
        safe_sub(safe_add(e, d), c) for e, d, c in zip(equity, total_debt, cash_sec)
    ]
    roic = [pct(n, ic) for n, ic in zip(nopat, invested_capital)]

    component_sum = []
    for i in range(N):
        total = (
            (operating_lease_assets[i] or 0)
            + (deferred_tax_assets[i] or 0)
            + (other_assets_tag[i] or 0)
        )
        if component_treatment[i] == "separate":
            total += non_marketable_equity[i] or 0
        component_sum.append(total if other_nca[i] is not None else None)

    noncurrent_liabilities = [
        safe_sub(t, c) for t, c in zip(total_liabilities, current_liabilities)
    ]
    component_liab_sum = [
        safe_add(safe_add(d, o), l)
        for d, o, l in zip(debt_ncur, operating_lease_liab, other_liab_tag)
    ]

    wacc: list[float | None] = []
    kd_pct: list[float | None] = []
    for i in range(N):
        e = market_value[i]
        d = total_debt[i]
        if e is None or d is None or interest[i] is None or avg_debt[i] is None:
            wacc.append(None)
            kd_pct.append(None)
            continue
        kd = interest[i] / avg_debt[i] * (1 - TAX) if avg_debt[i] else 0.0
        kd_pct.append(kd * 100)
        v = e + d
        wacc.append(((e / v) * KE + (d / v) * kd) * 100 if v else KE * 100)

    eva = [
        n - (w / 100) * ic if n is not None and w is not None and ic is not None else None
        for n, w, ic in zip(nopat, wacc, invested_capital)
    ]
    spread = [r - w if r is not None and w is not None else None for r, w in zip(roic, wacc)]


    def altman_z(i: int, equity_value: float | None) -> float | None:
        ta, tl, ca, cl = total_assets[i], total_liabilities[i], current_assets[i], current_liabilities[i]
        re, eb, rev = retained[i], ebit[i], revenue[i]
        if None in (ta, tl, ca, cl, re, eb, rev, equity_value) or ta == 0 or tl == 0:
            return None
        wc = ca - cl
        return (
            1.2 * (wc / ta)
            + 1.4 * (re / ta)
            + 3.3 * (eb / ta)
            + 0.6 * (equity_value / tl)
            + 1.0 * (rev / ta)
        )


    z_book = [altman_z(i, equity[i]) for i in range(N)]
    z_market = [altman_z(i, market_value[i]) for i in range(N)]

    # ---------- Ratios ----------
    current_ratio = [safe_div(a, b) for a, b in zip(current_assets, current_liabilities)]
    quick_ratio = [
        safe_div(safe_sub(a, i), b) for a, i, b in zip(current_assets, inventory, current_liabilities)
    ]
    cash_ratio = [safe_div(cs, b) for cs, b in zip(cash_sec, current_liabilities)]
    working_capital = [safe_sub(a, b) for a, b in zip(current_assets, current_liabilities)]
    wc_sales = [pct(w, r) for w, r in zip(working_capital, revenue)]
    liab_assets = [pct(t, a) for t, a in zip(total_liabilities, total_assets)]
    liab_equity = [safe_div(t, e) for t, e in zip(total_liabilities, equity)]
    assets_equity = [safe_div(a, e) for a, e in zip(total_assets, equity)]
    equity_assets = [pct(e, a) for e, a in zip(equity, total_assets)]
    debt_ebitda = [safe_div(d, e) for d, e in zip(total_debt, ebitda)]
    net_debt_ebitda = [safe_div(d, e) for d, e in zip(net_debt, ebitda)]
    icr = [safe_div(e, i) for e, i in zip(ebit, interest)]

    gross_margin = [pct(g, r) for g, r in zip(gross, revenue)]
    op_margin = [pct(e, r) for e, r in zip(ebit, revenue)]
    ebitda_margin = [pct(e, r) for e, r in zip(ebitda, revenue)]
    net_margin = [pct(n, r) for n, r in zip(net, revenue)]
    roa = [pct(n, a) for n, a in zip(net, total_assets)]
    roe = [pct(n, e) for n, e in zip(net, equity)]

    asset_turnover = [safe_div(r, a) for r, a in zip(revenue, total_assets)]
    inv_turnover = [safe_div(c, i) for c, i in zip(cogs, inventory)]
    dio = [safe_div(365, t) for t in inv_turnover]
    ar_turnover = [safe_div(r, a) for r, a in zip(revenue, ar)]
    dso = [safe_div(365, t) for t in ar_turnover]
    ap_turnover = [safe_div(c, a) for c, a in zip(cogs, ap)]
    dpo = [safe_div(365, t) for t in ap_turnover]
    ccc = [
        safe_add(safe_sub(d1, d2), d3)
        for d1, d2, d3 in zip(dio, dpo, dso)
    ]
    fixed_turnover = [safe_div(r, p) for r, p in zip(revenue, ppe)]
    equity_turnover = [safe_div(r, e) for r, e in zip(revenue, equity)]

    rev_growth = yoy(revenue)
    net_growth = yoy(net)
    dc_share = [pct(segments["Data Center"][i], revenue[i]) for i in range(N)]
    pe = [safe_div(m, n) for m, n in zip(market_value, net)]
    ev_ebitda = [
        safe_div(safe_sub(safe_add(m, d), cs), e)
        for m, d, cs, e in zip(market_value, total_debt, cash_sec, ebitda)
    ]

    # ---------- Valuation ----------
    pe_current = safe_div(current_price, eps[-1])
    ttm_net = net[-1]
    ttm_eps = eps[-1]
    if Q and q_end and D["fiscal_year_ends"][-1] < q_end:
        qy = Q.get("ytd_income") or {}
        qp = (Q.get("prior_year") or {}).get("ytd_income") or {}
        if qy.get("net_income") is not None and qp.get("net_income") is not None:
            ttm_net = (net[-1] or 0) + qy["net_income"] - qp["net_income"]
        if qy.get("eps_diluted") is not None and qp.get("eps_diluted") is not None:
            ttm_eps = (eps[-1] or 0) + qy["eps_diluted"] - qp["eps_diluted"]
    ttm_eps = safe_div(ttm_net, current_shares) or ttm_eps
    pe_ttm_current = safe_div(current_price, ttm_eps)
    ev_current = safe_add(safe_sub(current_market_cap, cash_sec[-1]), total_debt[-1])
    ev_ebitda_current = safe_div(ev_current, ebitda[-1])
    p_fcf_current = safe_div(current_market_cap, fcf[-1])
    fcf_yield_current = pct(fcf[-1], current_market_cap)
    ev_sales_current = safe_div(ev_current, revenue[-1])

    PE_MULTIPLES = [30, 35, 40, 45, 50]
    pe_values = [m * eps[-1] for m in PE_MULTIPLES]
    EV_MULTIPLES = [25, 30, 35, 40, 45]
    ev_values = [
        (m * ebitda[-1] - total_debt[-1] + cash_sec[-1]) / shares_diluted[-1]
        for m in EV_MULTIPLES
    ]
    PFCF_MULTIPLES = [35, 40, 45, 50, 55]
    pfcf_values = [m * fcf[-1] / shares_diluted[-1] for m in PFCF_MULTIPLES]

    fair_low = min(pe_values[1], ev_values[1])
    fair_high = max(pe_values[3], ev_values[3])
    fair_base = (pe_values[2] + ev_values[2]) / 2


    def valuation_verdict(price, base, low, high):
        if price is None or base is None or low is None or high is None:
            return "—"
        if price > high:
            return "Overvalued"
        if price > base:
            return "Modestly overvalued"
        if price < low:
            return "Undervalued"
        if price < base:
            return "Modestly undervalued"
        return "Fairly valued"


    verdict = valuation_verdict(current_price, fair_base, fair_low, fair_high)
    upside_base = pct(fair_base - current_price, current_price) if current_price else None
    upside_low = pct(fair_low - current_price, current_price) if current_price else None
    upside_high = pct(fair_high - current_price, current_price) if current_price else None

    DCF_GROWTH = [0.18, 0.15, 0.12, 0.10, 0.08, 0.06, 0.05, 0.04, 0.035, 0.03]
    DCF_MARGINS = [0.58, 0.56, 0.55, 0.54, 0.53, 0.52, 0.51, 0.50, 0.50, 0.50]
    DCF_SCENARIOS = {
        "Bear": dict(
            growth=[0.15, 0.10, 0.08, 0.06, 0.04, 0.03, 0.025, 0.02, 0.02, 0.02],
            margins=[0.55, 0.52, 0.50, 0.48, 0.46, 0.45, 0.44, 0.43, 0.42, 0.42],
            wacc=0.145,
            g=0.025,
        ),
        "Base": dict(growth=DCF_GROWTH, margins=DCF_MARGINS, wacc=0.138, g=0.030),
        "Bull": dict(
            growth=[0.22, 0.20, 0.17, 0.14, 0.11, 0.08, 0.06, 0.05, 0.04, 0.03],
            margins=[0.60, 0.59, 0.58, 0.57, 0.56, 0.55, 0.54, 0.53, 0.52, 0.52],
            wacc=0.125,
            g=0.035,
        ),
    }


    def dcf_per_share(growth, margins, wacc, g):
        if wacc <= g:
            return float("inf")
        rev = revenue[-1]
        pv = 0.0
        fcff = 0.0
        for i, (growth_i, margin_i) in enumerate(zip(growth, margins), 1):
            prev = rev
            rev *= 1 + growth_i
            nopat_i = rev * margin_i * (1 - TAX)
            da_i = rev * 0.015
            capex_i = rev * 0.03
            dnwc_i = (rev - prev) * 0.12
            fcff = nopat_i + da_i - capex_i - dnwc_i
            pv += fcff / (1 + wacc) ** i
        terminal = fcff * (1 + g) / (wacc - g)
        pv += terminal / (1 + wacc) ** len(growth)
        return (pv + net_cash[-1]) / shares_diluted[-1]


    dcf_values = {name: dcf_per_share(**params) for name, params in DCF_SCENARIOS.items()}
    dcf_bear = dcf_values["Bear"]
    dcf_base = dcf_values["Base"]
    dcf_bull = dcf_values["Bull"]

    if current_price is None:
        valuation_position = "Current price unavailable."
    elif current_price < fair_low:
        valuation_position = (
            "The current price is below the relative range and above the DCF downside anchor."
            if current_price > dcf_base
            else "The current price is below both the relative range and the DCF downside anchor."
        )
    elif current_price > fair_high:
        valuation_position = "The current price is above the relative range and far above the DCF."
    else:
        valuation_position = "The current price is inside the relative range and above the DCF downside anchor."


    def solve_terminal_growth(target, wacc):
        # Gordon growth is only defined for g < WACC; the value goes to infinity
        # as g approaches WACC, so the root always lies below this upper bound.
        lo, hi = 0.0, wacc - 1e-4
        for _ in range(100):
            mid = (lo + hi) / 2
            if dcf_per_share(DCF_GROWTH, DCF_MARGINS, wacc, mid) < target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2 * 100


    def solve_wacc(target, g):
        lo, hi = 0.03, 0.25
        for _ in range(80):
            mid = (lo + hi) / 2
            if dcf_per_share(DCF_GROWTH, DCF_MARGINS, mid, g) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2 * 100


    reverse_g = solve_terminal_growth(current_price, 0.138) if current_price else None
    reverse_wacc = solve_wacc(current_price, 0.03) if current_price else None

    # ---------- Forecast FY2027 ----------
    # Updated base: 9M FY2027 actuals + estimated Q4 FY2027 (+5% QoQ). If
    # data/nvda_quarters.json is missing, the previous annual scenario is kept.
    G_REV = 0.18
    GM_TARGET = 0.715
    OPEX_GROWTH = 0.18
    DA_GROWTH = 0.15
    Q4_MODEL = bool(Q and Q.get("periods"))

    if Q4_MODEL:
        _qi = Q["income"]
        _qy = Q["ytd_income"]
        _qyc = Q["ytd_cashflow"]
        _qb = Q["balance"]
        _q3_rev = _qi["revenue"][-1]
        Q4_QOQ = 0.05
        Q4_GM = safe_div(_qi["gross_profit"][-1], _q3_rev) or 0.0
        Q4_NM = safe_div(_qi["net_income"][-1], _q3_rev) or 0.0
        Q4_OPEX_RATIO = safe_div(_qy["operating_expenses"], _qy["revenue"]) or 0.0
        Q4_OM = Q4_GM - Q4_OPEX_RATIO
        Q4_DA_RATIO = safe_div(_qyc["depreciation_amortization"], _qy["revenue"]) or 0.0
        Q4_CFO_RATIO = safe_div(_qyc["cfo"], _qy["revenue"]) or 0.0
        Q4_CAPEX_RATIO = safe_div(_qyc["capex"], _qy["revenue"]) or 0.0
        Q4_DIV_RATIO = safe_div(_qyc["dividends"], _qy["revenue"]) or 0.0
        Q4_BUYBACK_RATIO = safe_div(_qyc["buybacks"], _qy["revenue"]) or 0.0
        Q4_INTEREST_RATIO = safe_div(_qy["interest_expense"], _qy["revenue"]) or 0.0
        Q4_REV = _q3_rev * (1 + Q4_QOQ)

        rev27 = _qy["revenue"] + Q4_REV
        gross27 = _qy["gross_profit"] + Q4_REV * Q4_GM
        opex27 = _qy["operating_expenses"] + Q4_REV * Q4_OPEX_RATIO
        ebit27 = gross27 - opex27
        net27 = _qy["net_income"] + Q4_REV * Q4_NM
        da27 = _qyc["depreciation_amortization"] + Q4_REV * Q4_DA_RATIO
        ebitda27 = ebit27 + da27
        INTEREST_27 = _qy["interest_expense"] + Q4_REV * Q4_INTEREST_RATIO
        CAPEX_27 = _qyc["capex"] + Q4_REV * Q4_CAPEX_RATIO
        cfo27 = _qyc["cfo"] + Q4_REV * Q4_CFO_RATIO
        fcf27 = cfo27 - CAPEX_27
        DIV_27 = _qyc["dividends"] + Q4_REV * Q4_DIV_RATIO
        BUYBACK_27 = _qyc["buybacks"] + Q4_REV * Q4_BUYBACK_RATIO
        cogs27 = rev27 - gross27
        debt27 = (_qb["debt_current"][-1] or 0) + (_qb["debt_noncurrent"][-1] or 0)
        cash27 = (_qb["cash"][-1] or 0) + fcf27 - DIV_27 - BUYBACK_27
        net_cash27 = cash27 + (_qb["marketable_total"][-1] or 0) - debt27
        icr27 = safe_div(ebit27, INTEREST_27)
        pretax27 = net27 / (1 - TAX) if TAX != 1 else None
        tax27 = (pretax27 - net27) if pretax27 is not None else None
        PROJ_LABEL = "FY2027E"
        PROJ_TITLE = "10. FY2027E — 9M Actual + Q4E"
        PROJ_NOTE = "9M actual + Q4E (+5% QoQ)"
        PROJ_GM_NOTE = f"Q4 GM {fmt_pct(Q4_GM * 100)}"
        PROJ_DEBT_NOTE = "Q3 FY2027 actual"
        PROJ_HEADING = "FY2027E — 9M Actual + Q4E"
        PROJ_TAB = "🔮 FY2027E Base"
        PROJ_ASSUMPTIONS = f"""
    <li>Base: 9M FY2027 actual + Q4 estimate (+5.0% QoQ).</li>
    <li>Q4 gross margin {fmt_pct(Q4_GM * 100)}; opex {fmt_pct(Q4_OPEX_RATIO * 100)} of revenue.</li>
    <li>Capex and cash flow anchored to the 9M FY2027 run-rate.</li>
    <li>Interest expense {fmt_b(INTEREST_27)}; tax rate {fmt_pct(TAX * 100)}.</li>
    <li>Dividends {fmt_b(DIV_27)}; buybacks {fmt_b(BUYBACK_27)}.</li>
    <li>Debt {fmt_b(debt27)} at Q3 FY2027 close; net cash {fmt_b(net_cash27)}.</li>
    """
        SENS_SCENARIOS = [
            ("Q4 growth -5 pp", Q4_QOQ - 0.05, Q4_GM),
            ("Base", Q4_QOQ, Q4_GM),
            ("Q4 growth +5 pp", Q4_QOQ + 0.05, Q4_GM),
            ("Q4 gross margin -2 pp", Q4_QOQ, Q4_GM - 0.02),
            ("Base (margin)", Q4_QOQ, Q4_GM),
            ("Q4 gross margin +2 pp", Q4_QOQ, Q4_GM + 0.02),
        ]

        def scenario(q4_growth: float, q4_gm: float):
            q4_rev = _q3_rev * (1 + q4_growth)
            r = _qy["revenue"] + q4_rev
            e = _qy["operating_income"] + q4_rev * (Q4_OM + (q4_gm - Q4_GM))
            n = _qy["net_income"] + q4_rev * (Q4_NM + (q4_gm - Q4_GM) * (1 - TAX))
            return r, e, n

    else:
        INTEREST_27 = 0.30e9
        CAPEX_27 = 8.0e9
        DIV_27 = 1.0e9
        BUYBACK_27 = 40.0e9
        rev27 = revenue[-1] * (1 + G_REV)
        cogs27 = rev27 * (1 - GM_TARGET)
        gross27 = rev27 * GM_TARGET
        opex27 = opex[-1] * (1 + OPEX_GROWTH)
        ebit27 = gross27 - opex27
        da27 = da[-1] * (1 + DA_GROWTH)
        ebitda27 = ebit27 + da27
        pretax27 = ebit27 - INTEREST_27
        tax27 = pretax27 * TAX
        net27 = pretax27 - tax27
        cfo27 = net27 + da27 + (sbc[-1] or 0)
        fcf27 = cfo27 - CAPEX_27
        debt27 = total_debt[-1]
        cash27 = cash[-1] + fcf27 - DIV_27 - BUYBACK_27
        icr27 = safe_div(ebit27, INTEREST_27)
        net_cash27 = cash27 + mkt_cur[-1] - debt27
        PROJ_LABEL = "FY2027P"
        PROJ_TITLE = "10. FY2027 Forecast — Base Case"
        PROJ_NOTE = "+18.0% anual"
        PROJ_GM_NOTE = "Gross margin 71.5%"
        PROJ_DEBT_NOTE = "—"
        PROJ_HEADING = "FY2027P — Base Case"
        PROJ_TAB = "🔮 FY2027P Base"
        PROJ_ASSUMPTIONS = """
    <li>Revenue +18.0% (deceleration from +65.5% in FY2026).</li>
    <li>Gross margin 71.5% (vs. 71.1% in FY2026).</li>
    <li>Operating expenses +18.0%; D&amp;A +15.0%.</li>
    <li>Interest expense USD 300M; tax rate 21%.</li>
    <li>Capex USD 8.0B; dividends USD 1.0B; buybacks USD 40.0B.</li>
    <li>Debt stable at USD 8.5B; net cash continues to grow.</li>
    """
        SENS_SCENARIOS = [
            ("Growth -10 pp", G_REV - 0.10, GM_TARGET),
            ("Base", G_REV, GM_TARGET),
            ("Growth +10 pp", G_REV + 0.10, GM_TARGET),
            ("Gross margin -2 pp", G_REV, GM_TARGET - 0.02),
            ("Base (margin)", G_REV, GM_TARGET),
            ("Gross margin +2 pp", G_REV, GM_TARGET + 0.02),
        ]

        def scenario(growth: float, gm: float):
            r = revenue[-1] * (1 + growth)
            e = r * gm - opex[-1] * (1 + OPEX_GROWTH)
            p = e - INTEREST_27
            n = p * (1 - TAX)
            return r, e, n


    # ---------- Charts ----------
    def base_layout(title: str, height: int = 380):
        return dict(
            title=dict(text=title, font=dict(size=15, color=NV_DARK)),
            template="plotly_white",
            height=height,
            margin=dict(l=55, r=25, t=55, b=45),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            hovermode="x unified",
        )


    figs = {}

    # 1. Revenue vs Net Income
    f = make_subplots(specs=[[{"secondary_y": True}]])
    f.add_trace(
        go.Bar(x=YEARS, y=[v / 1e9 for v in revenue], name="Revenue", marker_color=NV_GREEN),
        secondary_y=False,
    )
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=[v / 1e9 for v in net],
            name="Net income",
            mode="lines+markers",
            line=dict(color=NV_RED, width=3),
        ),
        secondary_y=True,
    )
    f.update_layout(**base_layout("1. Revenue vs Net Income (USD B)"))
    f.update_yaxes(title_text="Revenue (USD B)", secondary_y=False, tickprefix="$", ticksuffix="B")
    f.update_yaxes(title_text="Net income (USD B)", secondary_y=True, tickprefix="$", ticksuffix="B")
    figs["chart1"] = f

    # 2. Margins
    f = go.Figure()
    for name, series, color in [
        ("Gross margin", gross_margin, NV_GREEN),
        ("Operating margin", op_margin, NV_BLUE),
        ("EBITDA margin", ebitda_margin, NV_ORANGE),
        ("Net margin", net_margin, NV_RED),
    ]:
        f.add_trace(
            go.Scatter(
                x=YEARS,
                y=series,
                name=name,
                mode="lines+markers",
                line=dict(width=3, color=color),
            )
        )
    f.update_layout(**base_layout("2. Margin Trend (%)"), yaxis_title="%")
    f.update_yaxes(ticksuffix="%")
    figs["chart2"] = f

    # 3. Debt vs Equity vs Cash
    f = go.Figure()
    f.add_trace(
        go.Bar(
            x=YEARS,
            y=[v / 1e9 for v in total_debt],
            name="Financial debt",
            marker_color=NV_RED,
        )
    )
    f.add_trace(
        go.Bar(
            x=YEARS,
            y=[v / 1e9 for v in equity],
            name="Equity",
            marker_color=NV_GREEN,
        )
    )
    f.add_trace(
        go.Bar(
            x=YEARS,
            y=[v / 1e9 for v in cash_sec],
            name="Cash + securities",
            marker_color=NV_BLUE,
        )
    )
    f.update_layout(**base_layout("3. Debt vs Equity vs Cash (USD B)"), barmode="group")
    f.update_yaxes(title_text="USD B", tickprefix="$", ticksuffix="B")
    figs["chart3"] = f

    # 4. EVA and ROIC vs WACC
    f = make_subplots(specs=[[{"secondary_y": True}]])
    f.add_trace(
        go.Bar(
            x=YEARS,
            y=[v / 1e9 if v is not None else None for v in eva],
            name="EVA",
            marker_color=NV_GREEN,
        ),
        secondary_y=False,
    )
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=roic,
            name="ROIC (EVA, net capital)",
            mode="lines+markers",
            line=dict(color=NV_BLUE, width=3),
        ),
        secondary_y=True,
    )
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=wacc,
            name="WACC",
            mode="lines+markers",
            line=dict(color=NV_RED, width=3, dash="dash"),
        ),
        secondary_y=True,
    )
    f.add_hline(y=0, line_dash="dot", line_color="#777")
    f.update_layout(**base_layout("4. EVA and ROIC (EVA, net capital) vs WACC"))
    f.update_yaxes(title_text="EVA (USD B)", secondary_y=False, tickprefix="$", ticksuffix="B")
    f.update_yaxes(title_text="%", secondary_y=True, ticksuffix="%")
    max_roic = max((v for v in roic if v is not None), default=0)
    f.update_yaxes(range=[0, max_roic * 1.15], secondary_y=True)
    figs["chart4"] = f
    figs["chart4b"] = f

    # 5. Liquidez
    f = go.Figure()
    for name, series, color in [
        ("Current ratio", current_ratio, NV_GREEN),
        ("Quick ratio", quick_ratio, NV_BLUE),
        ("Cash ratio", cash_ratio, NV_ORANGE),
    ]:
        f.add_trace(
            go.Scatter(
                x=YEARS,
                y=series,
                name=name,
                mode="lines+markers",
                line=dict(width=3, color=color),
            )
        )
    f.add_hline(y=1.5, line_dash="dash", line_color=NV_GREEN, annotation_text="Current 1.5x")
    f.add_hline(y=1.0, line_dash="dash", line_color=NV_ORANGE, annotation_text="Quick 1.0x")
    f.update_layout(**base_layout("5. Liquidity Ratios"), yaxis_title="x")
    f.update_yaxes(ticksuffix="x")
    figs["chart5"] = f

    # 6. Solvencia
    f = make_subplots(specs=[[{"secondary_y": True}]])
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=liab_assets,
            name="Liabilities / Assets",
            mode="lines+markers",
            line=dict(width=3, color=NV_RED),
        ),
        secondary_y=False,
    )
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=debt_ebitda,
            name="Debt / EBITDA",
            mode="lines+markers",
            line=dict(width=3, color=NV_ORANGE, dash="dot"),
        ),
        secondary_y=True,
    )
    f.add_hline(y=60, line_dash="dash", line_color=NV_GREEN, annotation_text="Reference 60%")
    f.update_layout(**base_layout("6. Solvency and Leverage"))
    f.update_yaxes(title_text="Liabilities / Assets (%)", secondary_y=False, ticksuffix="%")
    f.update_yaxes(title_text="Debt / EBITDA (x)", secondary_y=True, ticksuffix="x")
    figs["chart6"] = f

    # 7. ROA y ROE
    f = go.Figure()
    f.add_trace(go.Bar(x=YEARS, y=roa, name="ROA", marker_color=NV_BLUE))
    f.add_trace(go.Bar(x=YEARS, y=roe, name="ROE", marker_color=NV_GREEN))
    f.update_layout(**base_layout("7. ROA and ROE (%)"), barmode="group")
    f.update_yaxes(title_text="%", ticksuffix="%")
    figs["chart7"] = f

    # 8. Cash conversion cycle
    f = go.Figure()
    f.add_trace(go.Bar(x=YEARS, y=dio, name="DIO (days)", marker_color=NV_BLUE))
    f.add_trace(go.Bar(x=YEARS, y=dso, name="DSO (days)", marker_color=NV_ORANGE))
    f.add_trace(go.Bar(x=YEARS, y=dpo, name="DPO (days)", marker_color=NV_GREEN))
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=ccc,
            name="CCC (days)",
            mode="lines+markers",
            line=dict(color=NV_RED, width=3),
        )
    )
    f.update_layout(**base_layout("8. Cash Conversion Cycle"), barmode="group")
    f.update_yaxes(title_text="days")
    figs["chart8"] = f

    # 9. Cash flow
    f = go.Figure()
    f.add_trace(go.Bar(x=YEARS, y=[v / 1e9 for v in cfo], name="FCO", marker_color=NV_GREEN))
    f.add_trace(go.Bar(x=YEARS, y=[v / 1e9 for v in cfi], name="FCI", marker_color=NV_ORANGE))
    f.add_trace(go.Bar(x=YEARS, y=[v / 1e9 for v in cff], name="FCFin", marker_color=NV_BLUE))
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=[v / 1e9 for v in fcf],
            name="Free cash flow",
            mode="lines+markers",
            line=dict(color=NV_RED, width=3),
        )
    )
    f.add_hline(y=0, line_dash="dot", line_color="#777")
    f.update_layout(**base_layout("9. Cash Flow and FCF (USD B)"), barmode="group")
    f.update_yaxes(title_text="USD B", tickprefix="$", ticksuffix="B")
    figs["chart9"] = f

    # 10. Forecast FY2027
    proj_years = [YEARS[-1], PROJ_LABEL]
    f = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.14,
        subplot_titles=("Revenue and EBITDA (USD B)", "Debt and ICR"),
        specs=[[{"secondary_y": False}], [{"secondary_y": True}]],
    )
    f.add_trace(
        go.Bar(
            x=proj_years,
            y=[revenue[-1] / 1e9, rev27 / 1e9],
            name="Revenue",
            marker_color=NV_GREEN,
        ),
        row=1,
        col=1,
    )
    f.add_trace(
        go.Bar(
            x=proj_years,
            y=[ebitda[-1] / 1e9, ebitda27 / 1e9],
            name="EBITDA",
            marker_color=NV_BLUE,
        ),
        row=1,
        col=1,
    )
    f.add_trace(
        go.Bar(
            x=proj_years,
            y=[total_debt[-1] / 1e9, debt27 / 1e9],
            name="Debt",
            marker_color=NV_RED,
        ),
        row=2,
        col=1,
    )
    f.add_trace(
        go.Scatter(
            x=proj_years,
            y=[icr[-1], icr27],
            name="ICR",
            mode="lines+markers",
            line=dict(color=NV_ORANGE, width=3),
        ),
        row=2,
        col=1,
        secondary_y=True,
    )
    f.update_layout(**base_layout(PROJ_TITLE, height=520))
    f.update_yaxes(title_text="USD B", row=1, col=1, tickprefix="$", ticksuffix="B")
    f.update_yaxes(title_text="Debt (USD B)", row=2, col=1, tickprefix="$", ticksuffix="B")
    f.update_yaxes(title_text="ICR (x)", row=2, col=1, secondary_y=True, ticksuffix="x")
    figs["chart10"] = f

    # 11. Segments
    f = make_subplots(specs=[[{"secondary_y": True}]])
    for label in SEGMENT_LABELS:
        f.add_trace(
            go.Bar(
                x=YEARS,
                y=[v / 1e9 if v is not None else None for v in segments[label]],
                name=label,
                marker_color=SEGMENT_COLORS[label],
            ),
            secondary_y=False,
        )
    f.add_trace(
        go.Scatter(
            x=YEARS,
            y=dc_share,
            name="Data Center (% of total)",
            mode="lines+markers",
            line=dict(color="#1a1a1a", width=3, dash="dot"),
        ),
        secondary_y=True,
    )
    f.update_layout(**base_layout("11. Revenue by Market (USD B)"), barmode="stack")
    f.update_yaxes(title_text="Revenue (USD B)", secondary_y=False, tickprefix="$", ticksuffix="B")
    f.update_yaxes(title_text="Data Center (%)", secondary_y=True, ticksuffix="%")
    figs["chart11"] = f

    # 12. Valuation football field
    val_labels = ["DCF bear–bull", "P/E (FY) 35–45x", "EV/EBITDA (FY) 30–40x", "Fair value range"]
    val_lows = [dcf_bear, pe_values[1], ev_values[1], fair_low]
    val_highs = [dcf_bull, pe_values[3], ev_values[3], fair_high]
    f = go.Figure()
    f.add_trace(
        go.Bar(
            y=val_labels,
            x=[high - low for low, high in zip(val_lows, val_highs)],
            base=val_lows,
            orientation="h",
            marker_color=[NV_GRAY, NV_BLUE, NV_GREEN, NV_DARK],
            text=[f"${low:,.2f}–${high:,.2f}" for low, high in zip(val_lows, val_highs)],
            textposition="inside",
            textfont=dict(color="white", size=11),
            name="Valuation range",
        )
    )
    f.add_trace(
        go.Scatter(
            x=[fair_base],
            y=["Fair value range"],
            mode="markers",
            marker=dict(symbol="diamond", size=14, color=NV_DARK),
            name="Fair value base",
        )
    )
    if current_price is not None:
        f.add_vline(
            x=current_price,
            line_dash="dash",
            line_color=NV_RED,
            annotation_text=f"Current ${current_price:,.2f}",
            annotation_position="top",
        )
    f.update_layout(**base_layout("12. Valuation — Football Field (USD per share)", height=420))
    f.update_xaxes(
        tickprefix="$",
        range=[min(val_lows) * 0.85, max(val_highs) * 1.08],
    )
    figs["chart12"] = f

    # ---------- Tablas ----------
    def table(headers, rows, table_id):
        th = "".join(f"<th>{h}</th>" for h in headers)
        trs = "".join(
            "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
        )
        return (
            f'<div class="table-wrap"><table id="{table_id}" class="data-table">'
            f"<thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>"
        )


    er_headers = ["Item", *YEARS]
    er_rows = [
        ["Revenue", *[fmt_m(v) for v in revenue]],
        ["Cost of revenue", *[fmt_m(v, paren=True) for v in cogs]],
        ["Gross profit", *[fmt_m(v) for v in gross]],
        ["R&D", *[fmt_m(v, paren=True) for v in rd]],
        ["SG&A", *[fmt_m(v, paren=True) for v in sga]],
        ["Total operating expenses", *[fmt_m(v, paren=True) for v in opex]],
        ["EBIT", *[fmt_m(v) for v in ebit]],
        ["Other income/(expense)", *[fmt_m(v) for v in nonop]],
        ["Interest expense", *[fmt_m(v, paren=True) for v in interest]],
        ["Pre-tax income", *[fmt_m(v) for v in pretax]],
        ["Income tax", *[fmt_m(v, paren=True) for v in tax]],
        ["Net income", *[fmt_m(v) for v in net]],
        ["Diluted EPS (USD)", *[fmt_eps(v) for v in eps]],
    ]
    table_er = table(er_headers, er_rows, "table-er")

    bg_headers = ["Item", *YEARS]
    bg_rows = [
        ["Cash and equivalents", *[fmt_m(v) for v in cash]],
        ["Marketable securities", *[fmt_m(v) for v in mkt_cur]],
        ["Accounts receivable", *[fmt_m(v) for v in ar]],
        ["Inventories", *[fmt_m(v) for v in inventory]],
        ["Other current assets", *[fmt_m(v) for v in other_ca]],
        ["Total current assets", *[fmt_m(v) for v in current_assets]],
        ["Net PP&E", *[fmt_m(v) for v in ppe]],
        ["Goodwill", *[fmt_m(v) for v in goodwill]],
        ["Intangibles", *[fmt_m(v) for v in intangibles]],
        ["Other non-current assets", *[fmt_m(v) for v in other_nca]],
        ["TOTAL ASSETS", *[fmt_m(v) for v in total_assets]],
        ["Accounts payable", *[fmt_m(v) for v in ap]],
        ["Accrued liabilities", *[fmt_m(v) for v in accrued]],
        ["Current debt", *[fmt_m(v) for v in debt_cur]],
        ["Other current liabilities", *[fmt_m(v) for v in other_cl]],
        ["Total current liabilities", *[fmt_m(v) for v in current_liabilities]],
        ["Non-current debt", *[fmt_m(v) for v in debt_ncur]],
        ["Other non-current liabilities", *[fmt_m(v) for v in other_ncl]],
        ["TOTAL LIABILITIES", *[fmt_m(v) for v in total_liabilities]],
        ["SHAREHOLDERS' EQUITY", *[fmt_m(v) for v in equity]],
        ["Retained earnings", *[fmt_m(v) for v in retained]],
        ["Total debt", *[fmt_m(v) for v in total_debt]],
        ["Net cash (cash + securities - debt)", *[fmt_m(v) for v in net_cash]],
    ]
    table_bg = table(bg_headers, bg_rows, "table-bg")


    def component_check(a, b):
        if a is None or b is None:
            return "—"
        return "OK" if abs(a - b) <= 1e6 else "FAIL"


    TREATMENT_LABELS = {
        "included": "Included in Other assets",
        "separate": "Separate line",
        "missing": "—",
        "mismatch": "FAIL",
    }
    comp_rows = [
        ["Operating lease assets", *[fmt_m(v) for v in operating_lease_assets]],
        ["Deferred tax assets", *[fmt_m(v) for v in deferred_tax_assets]],
        ["Non-marketable equity", *[fmt_m(v) for v in non_marketable_equity]],
        ["Other assets", *[fmt_m(v) for v in other_assets_tag]],
        ["Component sum", *[fmt_m(v) for v in component_sum]],
        ["Reported other non-current assets", *[fmt_m(v) for v in other_nca]],
        ["Treatment", *[TREATMENT_LABELS.get(t, "—") for t in component_treatment]],
        ["Check", *[component_check(a, b) for a, b in zip(component_sum, other_nca)]],
    ]
    table_comp = table(["Item", *YEARS], comp_rows, "table-comp")

    liab_comp_rows = [
        ["Non-current debt", *[fmt_m(v) for v in debt_ncur]],
        ["Operating lease liabilities", *[fmt_m(v) for v in operating_lease_liab]],
        ["Other long-term liabilities", *[fmt_m(v) for v in other_liab_tag]],
        ["Component sum", *[fmt_m(v) for v in component_liab_sum]],
        ["Reported non-current liabilities", *[fmt_m(v) for v in noncurrent_liabilities]],
        [
            "Check",
            *[
                component_check(a, b)
                for a, b in zip(component_liab_sum, noncurrent_liabilities)
            ],
        ],
    ]
    table_liab_comp = table(["Item", *YEARS], liab_comp_rows, "table-liab-comp")

    fl_headers = ["Item", *YEARS]
    fl_rows = [
        ["Operating cash flow (CFO)", *[fmt_m(v) for v in cfo]],
        ["CAPEX", *[fmt_m(v, paren=True) for v in capex]],
        ["Free cash flow (FCF)", *[fmt_m(v) for v in fcf]],
        ["Investing cash flow (CFI)", *[fmt_m(v) for v in cfi]],
        ["Financing cash flow (CFF)", *[fmt_m(v) for v in cff]],
        ["Dividends", *[fmt_m(v, paren=True) for v in dividends]],
        ["Share repurchases", *[fmt_m(v, paren=True) for v in buybacks]],
        ["Depreciation and amortization", *[fmt_m(v) for v in da]],
        ["Stock-based compensation", *[fmt_m(v) for v in sbc]],
    ]
    table_fl = table(fl_headers, fl_rows, "table-fl")

    ratio_headers = ["Ratio", *YEARS, "Reference"]
    liq_rows = [
        ["Current ratio", *[fmt_x(v) for v in current_ratio], "≥1.5x"],
        ["Quick ratio", *[fmt_x(v) for v in quick_ratio], "≥1.0x"],
        ["Cash ratio", *[fmt_x(v) for v in cash_ratio], "≥0.3x"],
        ["Working capital (USD M)", *[fmt_m(v) for v in working_capital], "Positivo"],
        ["Working capital / revenue", *[fmt_pct(v) for v in wc_sales], "—"],
    ]
    table_liq = table(ratio_headers, liq_rows, "table-liq")

    sol_rows = [
        ["Liabilities / Assets", *[fmt_pct(v) for v in liab_assets], "≤60%"],
        ["Liabilities / Equity", *[fmt_x(v) for v in liab_equity], "≤1.5x"],
        ["Assets / Equity", *[fmt_x(v) for v in assets_equity], "≤2.5x"],
        ["Equity ratio", *[fmt_pct(v) for v in equity_assets], "≥40%"],
        ["Debt / EBITDA", *[fmt_x(v) for v in debt_ebitda], "≤3.0x"],
        ["Net debt / EBITDA", *[fmt_x(v) for v in net_debt_ebitda], "≤2.5x"],
        ["Interest coverage (EBIT / interest)", *[fmt_x(v) for v in icr], "≥5.0x"],
    ]
    table_sol = table(ratio_headers, sol_rows, "table-sol")

    rent_rows = [
        ["Gross margin", *[fmt_pct(v) for v in gross_margin], "≥60%"],
        ["Operating margin", *[fmt_pct(v) for v in op_margin], "≥25%"],
        ["EBITDA margin", *[fmt_pct(v) for v in ebitda_margin], "≥30%"],
        ["Net margin", *[fmt_pct(v) for v in net_margin], "≥20%"],
        ["ROA", *[fmt_pct(v) for v in roa], "≥15%"],
        ["ROE", *[fmt_pct(v) for v in roe], "≥20%"],
        ["ROIC (EVA, net capital)", *[fmt_pct(v) for v in roic], "≥WACC"],
    ]
    table_rent = table(ratio_headers, rent_rows, "table-rent")

    ef_rows = [
        ["Asset turnover", *[fmt_x(v) for v in asset_turnover], "≥0.5x"],
        ["Inventory turnover", *[fmt_x(v) for v in inv_turnover], "≥4.0x"],
        ["DIO (days)", *[fmt_days(v) for v in dio], "≤90"],
        ["Receivables turnover", *[fmt_x(v) for v in ar_turnover], "≥6.0x"],
        ["DSO (days)", *[fmt_days(v) for v in dso], "≤60"],
        ["Payables turnover", *[fmt_x(v) for v in ap_turnover], "—"],
        ["DPO (days)", *[fmt_days(v) for v in dpo], "45-60"],
        ["Cash conversion cycle", *[fmt_days(v) for v in ccc], "≤60"],
        ["Fixed asset turnover", *[fmt_x(v) for v in fixed_turnover], "—"],
        ["Equity turnover", *[fmt_x(v) for v in equity_turnover], "—"],
    ]
    table_ef = table(ratio_headers, ef_rows, "table-ef")

    seg_headers = ["Market", *YEARS, "CAGR FY22-FY26", "% FY2026"]
    seg_rows = []
    for label in SEGMENT_LABELS:
        vals = segments[label]
        share = pct(vals[-1], revenue[-1]) if vals[-1] is not None else None
        seg_rows.append(
            [label, *[fmt_m(v) for v in vals], fmt_pct(cagr(vals)), fmt_pct(share)]
        )
    seg_rows.append(["Total", *[fmt_m(v) for v in revenue], fmt_pct(cagr(revenue)), "100.0%"])
    table_seg = table(seg_headers, seg_rows, "table-seg")

    seg_growth_headers = ["Market", "FY2025", "FY2026", "FY2026 change", "% FY2022", "% FY2026", "Δ share"]
    seg_growth_rows = []
    for label in SEGMENT_LABELS:
        vals = segments[label]
        share22 = pct(vals[0], revenue[0])
        share26 = pct(vals[-1], revenue[-1])
        delta = (share26 - share22) if share22 is not None and share26 is not None else None
        seg_growth_rows.append(
            [
                label,
                fmt_m(vals[-2]),
                fmt_m(vals[-1]),
                fmt_pct(yoy(vals)[-1]),
                fmt_pct(share22),
                fmt_pct(share26),
                "—" if delta is None else f"{delta:+.1f} pp",
            ]
        )
    table_seg_growth = table(seg_growth_headers, seg_growth_rows, "table-seg-growth")

    wacc_headers = ["Year", "Debt", "Equity (market)", "E/V", "D/V", "Ke", "Kd", "WACC"]
    wacc_rows = []
    for i, year in enumerate(YEARS):
        e, d = market_value[i], total_debt[i]
        v = (e or 0) + (d or 0)
        wacc_rows.append(
            [
                year,
                fmt_m(d),
                fmt_m(e),
                fmt_pct(100 * (e or 0) / v) if v else "—",
                fmt_pct(100 * (d or 0) / v) if v else "—",
                fmt_pct(KE * 100),
                fmt_pct(kd_pct[i]),
                fmt_pct(wacc[i]),
            ]
        )
    table_wacc = table(wacc_headers, wacc_rows, "table-wacc")

    eva_headers = ["Year", "EBIT", "NOPAT", "Invested capital", "WACC", "Capital charge", "EVA", "ROIC (EVA, net capital)", "Spread"]
    eva_rows = []
    for i, year in enumerate(YEARS):
        charge = (wacc[i] / 100) * invested_capital[i] if wacc[i] is not None and invested_capital[i] is not None else None
        eva_rows.append(
            [
                year,
                fmt_m(ebit[i]),
                fmt_m(nopat[i]),
                fmt_m(invested_capital[i]),
                fmt_pct(wacc[i]),
                fmt_m(charge),
                fmt_m(eva[i]),
                fmt_pct(roic[i]),
                fmt_pct(spread[i]),
            ]
        )
    table_eva = table(eva_headers, eva_rows, "table-eva")

    risk_headers = ["Risk", "Probability", "Impact", "Level", "Evidence"]
    risk_rows = [
        ["Data Center concentration", "High", "High", "🔴 Critical", f"Data Center = {fmt_pct(dc_share[-1])} of FY2026 revenue"],
        ["Customer concentration", "High", "High", "🔴 Critical", "Two direct customers = 22% + 14% of FY2026 revenue (10-K)"],
        ["Supplier concentration", "High", "Very High", "🔴 Critical", "Manufacturing dependent on TSMC; HBM and CoWoS"],
        ["Export controls / China", "High", "High", "🔴 Critical", "31% of revenue outside the US (10-K); advanced-chip restrictions"],
        ["AI capex cyclicality", "Medium", "Very High", "🟠 High", f"FY2026 growth {fmt_pct(rev_growth[-1])}, tied to hyperscalers"],
        ["Competition (AMD, ASICs, Intel)", "High", "Medium", "🟠 High", "High margins attract competition"],
        ["Valuation and expectations", "Medium", "High", "🟠 High", f"P/E (FY) {fmt_x(pe_current, 1)}; market cap {fmt_b(current_market_cap)}"],
        ["Inventory and commitments", "Medium", "Medium", "🟡 Moderate", f"DIO {fmt_days(dio[-1])} days; inventory {fmt_b(inventory[-1])}"],
        ["Taiwan geopolitics", "Medium", "Very High", "🔴 Critical", "Supply chain concentrated in Taiwan"],
        ["Roadmap execution", "Medium", "High", "🟠 High", "Blackwell/Rubin transition and supply capacity"],
    ]
    table_risks = table(risk_headers, risk_rows, "table-risks")

    mit_headers = ["Risk", "Mitigation strategy", "Horizon", "Owner"]
    mit_rows = [
        ["Data Center concentration", "Diversify Gaming, Auto and ProViz; long-term agreements", "12-36 months", "CEO / CFO"],
        ["Customer concentration", "Expand direct and indirect customer base; framework contracts", "12-24 months", "Sales"],
        ["Supplier concentration", "Dual-source HBM; TSMC Arizona; inventory buffers", "12-36 months", "COO / Supply Chain"],
        ["Export controls", "Compliance program; variants for permitted markets", "0-6 months", "Legal / CEO"],
        ["AI capex cyclicality", "Demand forecasting; flexible supply; recurring software", "Ongoing", "CFO / CEO"],
        ["Competition", "R&D; CUDA ecosystem; performance leadership", "Ongoing", "CTO"],
        ["Valuation", "Buybacks; communication; capital discipline", "Ongoing", "CFO / Board"],
        ["Inventory", "Demand planning; commitment visibility", "0-6 months", "COO / CFO"],
        ["Taiwan geopolitics", "Geographic diversification; business continuity", "12-36 months", "COO / Board"],
        ["Roadmap execution", "Talent; R&D investment; customer validation", "Ongoing", "CTO / CEO"],
    ]
    table_mit = table(mit_headers, mit_rows, "table-mit")

    proj_headers = ["Item", "FY2026 actual", PROJ_LABEL, "Assumption"]
    proj_rows = [
        ["Revenue", fmt_m(revenue[-1]), fmt_m(rev27), PROJ_NOTE],
        ["Cost of revenue", fmt_m(cogs[-1], paren=True), fmt_m(cogs27, paren=True), PROJ_GM_NOTE],
        ["Gross profit", fmt_m(gross[-1]), fmt_m(gross27), "—"],
        ["Operating expenses", fmt_m(opex[-1], paren=True), fmt_m(opex27, paren=True), PROJ_NOTE],
        ["EBIT", fmt_m(ebit[-1]), fmt_m(ebit27), "—"],
        ["EBITDA", fmt_m(ebitda[-1]), fmt_m(ebitda27), "—"],
        ["Interest expense", fmt_m(interest[-1], paren=True), fmt_m(INTEREST_27, paren=True), "—"],
        ["Net income", fmt_m(net[-1]), fmt_m(net27), "—"],
        ["Capex", fmt_m(capex[-1], paren=True), fmt_m(CAPEX_27, paren=True), PROJ_NOTE],
        ["FCF", fmt_m(fcf[-1]), fmt_m(fcf27), "—"],
        ["Financial debt", fmt_m(total_debt[-1]), fmt_m(debt27), PROJ_DEBT_NOTE],
        ["ICR", fmt_x(icr[-1]), fmt_x(icr27), "—"],
    ]
    table_proj = table(proj_headers, proj_rows, "table-proj")

    sens_headers = ["Scenario", f"{PROJ_LABEL} Revenue", f"{PROJ_LABEL} EBIT", f"{PROJ_LABEL} Net income"]
    sens_rows = []
    for label, growth, gm in SENS_SCENARIOS:
        r, e, n = scenario(growth, gm)
        sens_rows.append([label, fmt_m(r), fmt_m(e), fmt_m(n)])
    table_sens = table(sens_headers, sens_rows, "table-sens")

    kpi_headers = ["KPI", "FY2027 target", "FY2026 actual"]
    kpi_rows = [
        ["Revenue achievement", "≥95%", "—"],
        ["Gross margin", "≥70%", fmt_pct(gross_margin[-1])],
        ["Operating margin", "≥55%", fmt_pct(op_margin[-1])],
        ["FCF / revenue", "≥40%", fmt_pct(pct(fcf[-1], revenue[-1]))],
        ["Net cash / EBITDA", "≥0.3x", fmt_x(-net_debt_ebitda[-1])],
        ["Interest coverage", "≥10x", fmt_x(icr[-1])],
        ["Data Center / revenue", "≤85%", fmt_pct(dc_share[-1])],
        ["Capex / revenue", "≤10%", fmt_pct(pct(capex[-1], revenue[-1]))],
    ]
    table_kpi = table(kpi_headers, kpi_rows, "table-kpi")

    val_rows = [
        ["Current price", f"{fmt_price(current_price)} ({price_date} · {price_source})"],
        ["Fair value base", fmt_price(fair_base)],
        ["Fair value range", f"{fmt_price(fair_low)} – {fmt_price(fair_high)}"],
        ["Upside/downside vs base", fmt_signed(upside_base, 1, "%")],
        ["P/E (TTM)", fmt_x(pe_ttm_current, 1)],
        ["P/E (FY)", fmt_x(pe_current, 1)],
        ["Net income TTM", fmt_b(ttm_net)],
        ["EV/EBITDA (FY)", fmt_x(ev_ebitda_current, 1)],
        ["P/FCF (FY)", fmt_x(p_fcf_current, 1)],
        ["FCF yield (FY)", fmt_pct(fcf_yield_current)],
        ["Verdict", verdict],
    ]
    table_val = table(["Metric", "Value"], val_rows, "table-val")

    rel_rows = []
    for label, multiple, implied in [
        ("P/E (FY)", 35, pe_values[1]),
        ("P/E (FY)", 40, pe_values[2]),
        ("P/E (FY)", 45, pe_values[3]),
        ("EV/EBITDA (FY)", 30, ev_values[1]),
        ("EV/EBITDA (FY)", 35, ev_values[2]),
        ("EV/EBITDA (FY)", 40, ev_values[3]),
        ("P/FCF (FY)", 40, pfcf_values[1]),
        ("P/FCF (FY)", 45, pfcf_values[2]),
        ("P/FCF (FY)", 50, pfcf_values[3]),
    ]:
        rel_rows.append(
            [
                label,
                f"{multiple}x",
                fmt_price(implied),
                fmt_signed(pct(implied - current_price, current_price), 1, "%")
                if current_price
                else "—",
            ]
        )
    table_rel = table(
        ["Method", "Multiple", "Implied price", "vs current"], rel_rows, "table-rel"
    )

    dcf_meta = {
        "Bear": ("15% → 2%", "55% → 42%", 14.5, 2.5, dcf_bear),
        "Base": ("18% → 3%", "58% → 50%", 13.8, 3.0, dcf_base),
        "Bull": ("22% → 3%", "60% → 52%", 12.5, 3.5, dcf_bull),
    }
    dcf_rows = []
    for scenario, (growth_path, margin_path, wacc_value, terminal_g, value) in dcf_meta.items():
        dcf_rows.append(
            [
                scenario,
                growth_path,
                margin_path,
                f"{wacc_value:.1f}%",
                f"{terminal_g:.1f}%",
                fmt_price(value),
                fmt_signed(pct(value - current_price, current_price), 1, "%")
                if current_price
                else "—",
            ]
        )
    table_dcf = table(
        ["Scenario", "Growth path", "EBIT margin", "WACC", "Terminal g", "Value/share", "vs current"],
        dcf_rows,
        "table-dcf",
    )

    reverse_rows = [
        [
            "At 13.8% WACC",
            fmt_pct(reverse_g),
            "Terminal growth needed to justify the current price",
        ],
        [
            "At 3.0% terminal growth",
            fmt_pct(reverse_wacc),
            "WACC needed to justify the current price",
        ],
        [
            "Current price",
            fmt_price(current_price),
            f"As of {price_date} · {price_source}",
        ],
    ]
    table_reverse = table(["Check", "Value", "Interpretation"], reverse_rows, "table-reverse")

    conc_headers = ["#", "Finding", "Evidence"]
    conc_rows = [
        ["1", "Extraordinary growth", f"Revenue CAGR FY22-FY26 {fmt_pct(cagr(revenue))}; FY2026 {fmt_b(revenue[-1])}"],
        ["2", "World-class margins", f"Gross margin {fmt_pct(gross_margin[-1])}; operating {fmt_pct(op_margin[-1])}; net {fmt_pct(net_margin[-1])}"],
        ["3", "Creates economic value", f"ROIC (EVA, net capital) {fmt_pct(roic[-1])} vs WACC {fmt_pct(wacc[-1])}; EVA {fmt_b(eva[-1])}"],
        ["4", "Net-cash balance sheet", f"Cash + securities {fmt_b(cash_sec[-1])} vs debt {fmt_b(total_debt[-1])}"],
        ["5", "Cash generation", f"FCF {fmt_b(fcf[-1])}; CFO {fmt_b(cfo[-1])}"],
        ["6", "Data Center concentration", f"Data Center {fmt_pct(dc_share[-1])} of revenue (FY2022: {fmt_pct(dc_share[0])})"],
        ["7", "Capital returned", f"Buybacks {fmt_b(buybacks[-1])} + dividends {fmt_b(dividends[-1])} in FY2026"],
        ["8", "Strategic risk, not solvency risk", f"Debt/EBITDA {fmt_x(debt_ebitda[-1])}; ICR {fmt_x(icr[-1])}"],
    ]
    table_conc = table(conc_headers, conc_rows, "table-conc")

    rec_headers = ["Priority", "Action", "Horizon", "Expected impact"]
    rec_rows = [
        ["🔴 1", "Diversify revenue beyond Data Center", "12-36 months", "Reduces concentration"],
        ["🔴 2", "Secure supply capacity (TSMC/HBM)", "12-36 months", "Protects growth"],
        ["🟠 3", "Export-control compliance program", "0-6 months", "Mitigates regulatory risk"],
        ["🟠 4", "Maintain R&D and performance leadership", "Ongoing", "Defends margins"],
        ["🟠 5", "Inventory and purchase commitment management", "0-6 months", "Frees cash and reduces risk"],
        ["🟡 6", "Geopolitical risk committee", "Ongoing", "Continuous monitoring"],
        ["🟡 7", "Capital discipline in buybacks", "Ongoing", "Protects liquidity"],
        ["🟢 8", "Communicate sensitivity to the AI capex cycle", "1-2 months", "Aligns expectations"],
    ]
    table_rec = table(rec_headers, rec_rows, "table-rec")

    trend_headers = ["Indicator", *YEARS, "Trend"]
    trend_rows = [
        ["Revenue", *[fmt_b(v) for v in revenue], "📈"],
        ["EBITDA", *[fmt_b(v) for v in ebitda], "📈"],
        ["Net income", *[fmt_b(v) for v in net], "📈"],
        ["ROE", *[fmt_pct(v) for v in roe], "📈"],
        ["Liabilities / Assets", *[fmt_pct(v) for v in liab_assets], "📉"],
        ["Debt / EBITDA", *[fmt_x(v) for v in debt_ebitda], "📉"],
        ["ICR", *[fmt_x(v) for v in icr], "📈"],
        ["WACC", *[fmt_pct(v) for v in wacc], "—"],
        ["EVA", *[fmt_b(v) for v in eva], "📈"],
        ["FCF", *[fmt_b(v) for v in fcf], "📈"],
    ]
    table_trend = table(trend_headers, trend_rows, "table-trend")

    # ---------- KPIs ----------
    rev26 = revenue[-1]
    net26 = net[-1]
    rev_growth_26 = rev_growth[-1]
    net_growth_26 = net_growth[-1]
    gm26 = gross_margin[-1]
    roe26 = roe[-1]
    debt_ebitda26 = debt_ebitda[-1]
    net_cash26 = net_cash[-1]
    eva26 = eva[-1]
    dc_share26 = dc_share[-1]
    spread26 = spread[-1]
    cagr_rev = cagr(revenue)
    cagr_net = cagr(net)

    # ---------- Latest quarter (10-Q) ----------
    q_tab_button = ""
    q_tab_html = ""
    q_overview_banner = ""

    if Q and Q.get("periods"):
        q_labels = [p["label"] for p in Q["periods"]]
        q_last = len(q_labels) - 1
        qi = Q["income"]
        qb = Q["balance"]
        qc = Q["cashflow"]
        qy = Q["ytd_income"]
        qyc = Q["ytd_cashflow"]
        qp = Q["prior_year"]
        qs = Q["segments"]
        prior_label = f"Q3 FY{int(Q['prior_year_q3']['end'][:4]) + 1}"

        q_rev = qi["revenue"]
        q_net = qi["net_income"]
        q_eps = qi["eps_diluted"]
        q_gm = [pct(g, r) for g, r in zip(qi["gross_profit"], q_rev)]
        q_om = [pct(o, r) for o, r in zip(qi["operating_income"], q_rev)]
        q_nm = [pct(n, r) for n, r in zip(q_net, q_rev)]
        q_rev_yoy = pct(safe_sub(q_rev[-1], qp["income"]["revenue"]), qp["income"]["revenue"])
        q_net_yoy = pct(safe_sub(q_net[-1], qp["income"]["net_income"]), qp["income"]["net_income"])
        q_eps_yoy = pct(safe_sub(q_eps[-1], qp["income"]["eps_diluted"]), qp["income"]["eps_diluted"])
        q_rev_qoq = pct(safe_sub(q_rev[-1], q_rev[-2]), q_rev[-2]) if len(q_rev) > 1 else None
        q_fcf = qc["fcf"][-1]
        q_fcf_ytd = qyc["fcf"]
        q_net_cash = (
            (qb["cash"][-1] or 0)
            + (qb["marketable_total"][-1] or 0)
            - (qb["debt_current"][-1] or 0)
            - (qb["debt_noncurrent"][-1] or 0)
        )
        q_dc_share = pct(qs["market_platform"]["revenue"]["q3_fy_current"][0], q_rev[-1])
        q_edge_share = pct(qs["market_platform"]["revenue"]["q3_fy_current"][3], q_rev[-1])
        q_gm_prior = pct(qp["income"]["gross_profit"], qp["income"]["revenue"])
        q_om_prior = pct(qp["income"]["operating_income"], qp["income"]["revenue"])
        q_nm_prior = pct(qp["income"]["net_income"], qp["income"]["revenue"])

        # --- Quarterly charts ---
        qx = [prior_label, *q_labels]
        f = make_subplots(specs=[[{"secondary_y": True}]])
        f.add_trace(
            go.Bar(
                x=qx,
                y=[qp["income"]["revenue"] / 1e9, *[v / 1e9 for v in q_rev]],
                name="Revenue",
                marker_color=NV_GREEN,
            ),
            secondary_y=False,
        )
        f.add_trace(
            go.Scatter(
                x=qx,
                y=[qp["income"]["net_income"] / 1e9, *[v / 1e9 for v in q_net]],
                name="Net income",
                mode="lines+markers",
                line=dict(color=NV_RED, width=3),
            ),
            secondary_y=True,
        )
        f.update_layout(**base_layout("13. Revenue vs Net Income by Quarter (USD B)"))
        f.update_yaxes(title_text="Revenue (USD B)", secondary_y=False, tickprefix="$", ticksuffix="B")
        f.update_yaxes(title_text="Net income (USD B)", secondary_y=True, tickprefix="$", ticksuffix="B")
        figs["chart13"] = f

        f = go.Figure()
        for name, vals, color in [
            ("Gross margin", [q_gm_prior, *q_gm], NV_GREEN),
            ("Operating margin", [q_om_prior, *q_om], NV_BLUE),
            ("Net margin", [q_nm_prior, *q_nm], NV_RED),
        ]:
            f.add_trace(
                go.Scatter(
                    x=qx,
                    y=vals,
                    name=name,
                    mode="lines+markers",
                    line=dict(width=3, color=color),
                )
            )
        f.update_layout(**base_layout("14. Quarterly Margins (%)"), yaxis_title="%")
        f.update_yaxes(ticksuffix="%")
        figs["chart14"] = f

        mkt = qs["market_platform"]["revenue"]
        mkt_labels = ["Data Center", "Edge Computing"]
        mkt_cur = [mkt["q3_fy_current"][0] / 1e9, mkt["q3_fy_current"][3] / 1e9]
        mkt_prior = [mkt["q3_fy_prior"][0] / 1e9, mkt["q3_fy_prior"][3] / 1e9]
        f = go.Figure()
        f.add_trace(
            go.Bar(x=mkt_labels, y=mkt_cur, name="Q3 FY2027", marker_color=NV_GREEN)
        )
        f.add_trace(
            go.Bar(x=mkt_labels, y=mkt_prior, name=prior_label, marker_color=NV_GRAY)
        )
        f.update_layout(
            **base_layout("15. Revenue by Market: Q3 FY2027 vs Q3 FY2026 (USD B)"),
            barmode="group",
        )
        f.update_yaxes(tickprefix="$", ticksuffix="B")
        figs["chart15"] = f

        seg = qs["reportable"]["revenue"]
        f = go.Figure()
        f.add_trace(
            go.Bar(
                x=qs["reportable"]["labels"],
                y=[v / 1e9 for v in seg["q3_fy_current"]],
                name="Q3 FY2027",
                marker_color=NV_GREEN,
            )
        )
        f.add_trace(
            go.Bar(
                x=qs["reportable"]["labels"],
                y=[v / 1e9 for v in seg["q3_fy_prior"]],
                name=prior_label,
                marker_color=NV_GRAY,
            )
        )
        f.update_layout(
            **base_layout("16. Reportable Segments: Revenue (USD B)"),
            barmode="group",
        )
        f.update_yaxes(tickprefix="$", ticksuffix="B")
        figs["chart16"] = f

        # --- Tablas trimestrales ---
        q_income_rows = [
            ["Revenue", *[fmt_m(v) for v in qi["revenue"]], fmt_m(qy["revenue"])],
            ["Cost of revenue", *[fmt_m(v) for v in qi["cost_of_revenue"]], fmt_m(qy["cost_of_revenue"])],
            ["Gross profit", *[fmt_m(v) for v in qi["gross_profit"]], fmt_m(qy["gross_profit"])],
            ["Research and development", *[fmt_m(v) for v in qi["research_development"]], fmt_m(qy["research_development"])],
            ["Sales, general and administrative", *[fmt_m(v) for v in qi["selling_general_admin"]], fmt_m(qy["selling_general_admin"])],
            ["Total operating expenses", *[fmt_m(v) for v in qi["operating_expenses"]], fmt_m(qy["operating_expenses"])],
            ["Operating income", *[fmt_m(v) for v in qi["operating_income"]], fmt_m(qy["operating_income"])],
            ["Other income/(expense)", *[fmt_m(v) for v in qi["nonoperating_income"]], fmt_m(qy["nonoperating_income"])],
            ["Pre-tax income", *[fmt_m(v) for v in qi["pretax_income"]], fmt_m(qy["pretax_income"])],
            ["Income tax", *[fmt_m(v) for v in qi["income_tax"]], fmt_m(qy["income_tax"])],
            ["Net income", *[fmt_m(v) for v in qi["net_income"]], fmt_m(qy["net_income"])],
            ["Diluted EPS (USD)", *[fmt_eps(v) for v in qi["eps_diluted"]], fmt_eps(qy["eps_diluted"])],
        ]
        table_q_income = table(
            ["Item", *q_labels, Q["ytd"]["label"]],
            q_income_rows,
            "table-q-income",
        )

        def q_balance_row(label, key):
            return [
                label,
                fmt_m(qb[key][-1]),
                fmt_m(qb[key][-2]) if len(qb[key]) > 1 else "—",
                fmt_m(qp["balance"].get(key)),
            ]

        q_balance_rows = [
            q_balance_row("Cash and equivalents", "cash"),
            q_balance_row("Marketable securities", "marketable_total"),
            q_balance_row("Accounts receivable", "accounts_receivable"),
            q_balance_row("Inventories", "inventory"),
            q_balance_row("Prepaid and other current assets", "prepaid_other_current"),
            q_balance_row("Total current assets", "current_assets"),
            q_balance_row("Net PP&E", "ppe"),
            q_balance_row("Operating lease assets", "operating_lease_assets"),
            q_balance_row("Goodwill", "goodwill"),
            q_balance_row("Intangible assets, net", "intangibles"),
            q_balance_row("Deferred income tax assets", "deferred_tax_assets"),
        ]
        # Non-marketable securities and other assets are grouped so that the
        # comparative column (Q3 FY2026) reconciles with the published balance
        # sheet, which does not break out both lines with separate XBRL tags.
        q_balance_rows.append(
            [
                "Other non-current assets",
                fmt_m((qb["non_marketable_securities"][-1] or 0) + (qb["other_assets"][-1] or 0)),
                fmt_m((qb["non_marketable_securities"][-2] or 0) + (qb["other_assets"][-2] or 0))
                if len(qb["non_marketable_securities"]) > 1
                else "—",
                fmt_m((qp["balance"].get("non_marketable_securities") or 0) + (qp["balance"].get("other_assets") or 0)),
            ]
        )
        q_balance_rows += [
            q_balance_row("TOTAL ASSETS", "total_assets"),
            q_balance_row("Accounts payable", "accounts_payable"),
            q_balance_row("Accrued liabilities", "accrued_liabilities"),
            q_balance_row("Current debt", "debt_current"),
            q_balance_row("Total current liabilities", "current_liabilities"),
            q_balance_row("Non-current debt", "debt_noncurrent"),
            q_balance_row("Operating lease liabilities", "operating_lease_liabilities"),
            q_balance_row("Other non-current liabilities", "other_noncurrent_liabilities"),
            q_balance_row("TOTAL LIABILITIES", "total_liabilities"),
            q_balance_row("Total equity", "equity"),
            q_balance_row("Retained earnings", "retained_earnings"),
        ]
        table_q_balance = table(
            ["Item", q_labels[-1], q_labels[-2] if len(q_labels) > 1 else "—", prior_label],
            q_balance_rows,
            "table-q-balance",
        )

        q_cf_rows = [
            ["Operating cash flow (CFO)", *[fmt_m(v) for v in qc["cfo"]], fmt_m(qyc["cfo"])],
            ["Capex", *[fmt_m(v) for v in qc["capex"]], fmt_m(qyc["capex"])],
            ["Free cash flow (FCF)", *[fmt_m(v) for v in qc["fcf"]], fmt_m(qyc["fcf"])],
            ["Investing cash flow (CFI)", *[fmt_m(v) for v in qc["cfi"]], fmt_m(qyc["cfi"])],
            ["Financing cash flow (CFF)", *[fmt_m(v) for v in qc["cff"]], fmt_m(qyc["cff"])],
            ["Dividends", *[fmt_m(v) for v in qc["dividends"]], fmt_m(qyc["dividends"])],
            ["Share repurchases", *[fmt_m(v) for v in qc["buybacks"]], fmt_m(qyc["buybacks"])],
            ["Depreciation and amortization", *[fmt_m(v) for v in qc["depreciation_amortization"]], fmt_m(qyc["depreciation_amortization"])],
            ["Stock-based compensation", *[fmt_m(v) for v in qc["share_based_comp"]], fmt_m(qyc["share_based_comp"])],
            ["Change in cash", *[fmt_m(v) for v in qc["change_in_cash"]], fmt_m(qyc["change_in_cash"])],
        ]
        table_q_cashflow = table(
            ["Item", *q_labels, Q["ytd"]["label"]],
            q_cf_rows,
            "table-q-cashflow",
        )

        seg_rev = qs["reportable"]["revenue"]
        seg_op = qs["reportable"]["operating_income"]
        q_seg_rows = []
        for i, name in enumerate(qs["reportable"]["labels"]):
            q_seg_rows.append(
                [
                    name,
                    fmt_m(seg_rev["q3_fy_current"][i]),
                    fmt_m(seg_rev["q3_fy_prior"][i]),
                    fmt_pct(pct(safe_sub(seg_rev["q3_fy_current"][i], seg_rev["q3_fy_prior"][i]), seg_rev["q3_fy_prior"][i])),
                    fmt_m(seg_rev["ytd_current"][i]),
                    fmt_m(seg_rev["ytd_prior"][i]),
                    fmt_pct(pct(safe_sub(seg_rev["ytd_current"][i], seg_rev["ytd_prior"][i]), seg_rev["ytd_prior"][i])),
                ]
            )
        table_q_segments = table(
            ["Segment", "Q3 FY2027 Revenue", "Q3 FY2026 Revenue", "% change", "9M FY2027 Revenue", "9M FY2026 Revenue", "% change"],
            q_seg_rows,
            "table-q-segments",
        )

        q_seg_op_rows = []
        for i, name in enumerate(qs["reportable"]["labels"]):
            q_seg_op_rows.append(
                [
                    name,
                    fmt_m(seg_op["q3_fy_current"][i]),
                    fmt_m(seg_op["q3_fy_prior"][i]),
                    fmt_pct(pct(seg_op["q3_fy_current"][i], seg_rev["q3_fy_current"][i])),
                    fmt_pct(pct(seg_op["q3_fy_prior"][i], seg_rev["q3_fy_prior"][i])),
                    fmt_m(seg_op["ytd_current"][i]),
                    fmt_m(seg_op["ytd_prior"][i]),
                ]
            )
        table_q_seg_op = table(
            ["Segment", "Q3 FY2027 Op. income", "Q3 FY2026 Op. income", "Q3 FY2027 Margin", "Q3 FY2026 Margin", "9M FY2027 Op. income", "9M FY2026 Op. income"],
            q_seg_op_rows,
            "table-q-seg-op",
        )

        mkt_rev = qs["market_platform"]["revenue"]
        q_mkt_rows = []
        for i, name in enumerate(qs["market_platform"]["labels"]):
            q_mkt_rows.append(
                [
                    name,
                    fmt_m(mkt_rev["q3_fy_current"][i]),
                    fmt_m(mkt_rev["q3_fy_prior"][i]),
                    fmt_pct(pct(safe_sub(mkt_rev["q3_fy_current"][i], mkt_rev["q3_fy_prior"][i]), mkt_rev["q3_fy_prior"][i])),
                    fmt_m(mkt_rev["ytd_current"][i]),
                    fmt_m(mkt_rev["ytd_prior"][i]),
                    fmt_pct(pct(safe_sub(mkt_rev["ytd_current"][i], mkt_rev["ytd_prior"][i]), mkt_rev["ytd_prior"][i])),
                ]
            )
        table_q_market = table(
            ["Market", "Q3 FY2027", "Q3 FY2026", "% change", "9M FY2027", "9M FY2026", "% change"],
            q_mkt_rows,
            "table-q-market",
        )

        geo_rev = qs["geography"]["revenue"]
        q_geo_rows = []
        for i, name in enumerate(qs["geography"]["labels"]):
            q_geo_rows.append(
                [
                    name,
                    fmt_m(geo_rev["q3_fy_current"][i]),
                    fmt_m(geo_rev["q3_fy_prior"][i]),
                    fmt_pct(pct(safe_sub(geo_rev["q3_fy_current"][i], geo_rev["q3_fy_prior"][i]), geo_rev["q3_fy_prior"][i])),
                    fmt_m(geo_rev["ytd_current"][i]),
                    fmt_m(geo_rev["ytd_prior"][i]),
                    fmt_pct(pct(safe_sub(geo_rev["ytd_current"][i], geo_rev["ytd_prior"][i]), geo_rev["ytd_prior"][i])),
                ]
            )
        table_q_geo = table(
            ["Geography", "Q3 FY2027", "Q3 FY2026", "% change", "9M FY2027", "9M FY2026", "% change"],
            q_geo_rows,
            "table-q-geo",
        )

        q_tab_button = (
            '<button class="tab-btn" role="tab" aria-selected="false" '
            'id="tabbtn-q3fy27" aria-controls="tab-q3fy27" '
            'onclick="showTab(\'q3fy27\', this)">'
            "🆕 Q3 FY2027</button>"
        )
        q_overview_banner = f"""
<div class="ok" style="margin-bottom:18px">
  <b>Q3 FY2027 update (10-Q filed Dec 9, 2026):</b>
  revenue {fmt_b(q_rev[-1])} ({fmt_signed(q_rev_yoy, 1, "%")} YoY),
  net income {fmt_b(q_net[-1])} ({fmt_signed(q_net_yoy, 1, "%")} YoY),
  diluted EPS {fmt_eps(q_eps[-1])}.
  <button class="tab-btn" style="margin-left:8px" onclick="showTab('q3fy27', this)">View quarter</button>
</div>
"""
        q_tab_html = f"""
<!-- TAB: Q3 FY2027 -->
<div id="tab-q3fy27" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-q3fy27" aria-hidden="true">
  <h2>Q3 FY2027 — Quarter ended October 25, 2026</h2>
  <div class="note">
    Source: 10-Q filed on {Q['latest_10q']['filed']} (accession
    <code>{Q['latest_10q']['accn']}</code>), SEC XBRL data.
    {Q['meta']['note_q4_weeks']}
  </div>
  <div class="kpi-grid">
    <div class="kpi"><div class="label">Q3 FY2027 Revenue</div><div class="value">{fmt_b(q_rev[-1])}</div><div class="delta">{fmt_signed(q_rev_yoy, 1, "%")} YoY · {fmt_signed(q_rev_qoq, 1, "%")} QoQ</div></div>
    <div class="kpi green"><div class="label">Q3 FY2027 Net Income</div><div class="value">{fmt_b(q_net[-1])}</div><div class="delta">{fmt_signed(q_net_yoy, 1, "%")} YoY</div></div>
    <div class="kpi green"><div class="label">Q3 Gross Margin</div><div class="value">{fmt_pct(q_gm[-1])}</div><div class="delta">vs {fmt_pct(q_gm_prior)} in Q3 FY2026</div></div>
    <div class="kpi green"><div class="label">Q3 Operating Margin</div><div class="value">{fmt_pct(q_om[-1])}</div><div class="delta">vs {fmt_pct(q_om_prior)} in Q3 FY2026</div></div>
    <div class="kpi green"><div class="label">Q3 Diluted EPS</div><div class="value">{fmt_eps(q_eps[-1])}</div><div class="delta">{fmt_signed(q_eps_yoy, 1, "%")} YoY</div></div>
    <div class="kpi green"><div class="label">9M FY2027 FCF</div><div class="value">{fmt_b(q_fcf_ytd)}</div><div class="delta">CFO {fmt_b(qyc['cfo'])} − capex {fmt_b(qyc['capex'])}</div></div>
    <div class="kpi green"><div class="label">Net cash</div><div class="value">{fmt_b(q_net_cash)}</div><div class="delta">Cash + marketable securities − debt</div></div>
    <div class="kpi orange"><div class="label">Data Center</div><div class="value">{fmt_pct(q_dc_share)}</div><div class="delta">of Q3 revenue · Edge {fmt_pct(q_edge_share)}</div></div>
  </div>
  <div class="grid2" style="margin-top:18px">
    <div class="card"><div id="chart13"></div></div>
    <div class="card"><div id="chart14"></div></div>
  </div>
  <h2>Quarterly Income Statement (USD millions)</h2>
  {table_q_income}
  <h2>Balance Sheet (USD millions)</h2>
  {table_q_balance}
  <div class="note">
    In Q3 FY2027, “Other non-current assets” includes {fmt_b(qb['non_marketable_securities'][-1])}
    of non-marketable securities. The Q3 FY2026 comparative balance does not break them out with a separate XBRL tag,
    so they appear grouped.
  </div>
  <h2>Cash Flow (USD millions)</h2>
  {table_q_cashflow}
  <div class="note">
    10-Qs report cash flow cumulatively (3M/6M/9M), not quarter by quarter.
    Q1 uses the 3M figure; Q2 = 6M − Q1 and Q3 = 9M − 6M.
  </div>
  <h2>Reportable Segments</h2>
  <div class="note">
    NVIDIA changed its presentation in FY2027: reportable segments are
    <b>Compute &amp; Networking</b> and <b>Graphics</b>. The annual FY2022–FY2026 series
    in the “Segments” tab use the previous structure and are not directly
    comparable with these quarters.
  </div>
  {table_q_segments}
  <h2>Operating Income by Segment</h2>
  {table_q_seg_op}
  <div class="grid2">
    <div class="card"><div id="chart15"></div></div>
    <div class="card"><div id="chart16"></div></div>
  </div>
  <h2>Revenue by Market</h2>
  <div class="note">
    <b>Data Center</b> is the sum of <b>Hyperscale</b> and <b>AI Clouds, Industrial
    &amp; Enterprise (ACIE)</b>; do not sum the four rows. <b>Edge Computing</b>
    is the separate category (gaming, workstations and automotive).
  </div>
  {table_q_market}
  <h2>Revenue by Geography</h2>
  {table_q_geo}
  <div class="note">
    <b>Read:</b> growth remains concentrated in Data Center
    ({fmt_pct(q_dc_share)} of quarterly revenue, {fmt_signed(pct(safe_sub(mkt_rev['q3_fy_current'][0], mkt_rev['q3_fy_prior'][0]), mkt_rev['q3_fy_prior'][0]), 1, "%")} YoY).
    Net cash and FCF remain positive despite higher capex,
    inventories and accounts receivable.
  </div>
</div>
"""

    # ---------- HTML ----------
    CSS = """
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #f1f5ee; color: #222; }
header { background: linear-gradient(135deg, #0d1b0d, #1b5e20); color: white; padding: 24px 32px; }
header h1 { margin: 0; font-size: 26px; }
header p { margin: 6px 0 0; opacity: 0.9; font-size: 14px; }
.container { max-width: 1400px; margin: 0 auto; padding: 20px; }
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }
.kpi { background: white; border-radius: 10px; padding: 16px; box-shadow: 0 2px 6px rgba(0,0,0,0.08); border-left: 5px solid #76b900; }
.kpi .label { font-size: 12px; color: #666; text-transform: uppercase; letter-spacing: 0.5px; }
.kpi .value { font-size: 24px; font-weight: 700; margin-top: 6px; }
.kpi .delta { font-size: 12px; margin-top: 4px; color: #555; }
.kpi.red { border-left-color: #c62828; }
.kpi.green { border-left-color: #2e7d32; }
.kpi.orange { border-left-color: #ef6c00; }
.tabs { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 20px; }
.tab-btn { background: white; border: 1px solid #cfd8dc; padding: 10px 16px; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: 600; color: #455a64; }
.tab-btn.active { background: #1b5e20; color: white; border-color: #1b5e20; }
.tab-content { display: none; }
.tab-content.active { display: block; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
.grid3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 18px; }
.card { background: white; border-radius: 10px; padding: 14px; box-shadow: 0 2px 6px rgba(0,0,0,0.08); }
h2 { color: #1b5e20; font-size: 20px; margin: 28px 0 12px; border-bottom: 2px solid #c8e6c9; padding-bottom: 6px; }
h3 { color: #2e7d32; font-size: 16px; margin: 18px 0 8px; }
.table-wrap { width: 100%; max-width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }
table.data-table { width: 100%; border-collapse: collapse; font-size: 13px; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 6px rgba(0,0,0,0.08); margin-bottom: 18px; }
table.data-table th { background: #1b5e20; color: white; padding: 10px 8px; text-align: left; font-weight: 600; }
table.data-table td { padding: 8px; border-bottom: 1px solid #eceff1; }
table.data-table tr:hover { background: #f1f8e9; }
table.data-table tr:last-child td { font-weight: 700; background: #e8f5e9; }
.note { background: #fff8e1; border-left: 4px solid #ffb300; padding: 10px 14px; border-radius: 6px; font-size: 13px; margin: 10px 0; }
.alert { background: #ffebee; border-left: 4px solid #c62828; padding: 10px 14px; border-radius: 6px; font-size: 13px; margin: 10px 0; }
.ok { background: #e8f5e9; border-left: 4px solid #2e7d32; padding: 10px 14px; border-radius: 6px; font-size: 13px; margin: 10px 0; }
footer { text-align: center; padding: 20px; color: #78909c; font-size: 12px; }
ul { margin: 8px 0 16px 20px; }
li { margin: 4px 0; }
@media (max-width: 900px) {
  .grid2, .grid3 { grid-template-columns: 1fr; }
  .container { padding: 12px; }
}
"""

    PLOTLY_JS = get_plotlyjs()

    warnings_html = "".join(
        f"<li>{escape(str(w))}</li>" for w in D["validation"].get("warnings", [])
    )
    validation_banner = ""
    if not D["validation"].get("ok", True):
        validation_banner = (
            '<div class="alert"><b>Data validation failed.</b> '
            "Review data/nvda_fy.json before using the figures.</div>"
        )
    data_notes = (
        '<div class="note"><b>Data notes:</b><ul>'
        + (warnings_html or "<li>No warnings.</li>")
        + "</ul></div>"
    )

    head = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Financial Dashboard — NVIDIA Corporation (NVDA)</title>
<script>__PLOTLY_JS__</script>
<style>__CSS__</style>
</head>
<body>
<header>
  <h1>📊 Financial Dashboard — NVIDIA Corporation (NVDA)</h1>
  <p>Comprehensive analysis FY2022–FY2026 + Q3 FY2027 · SEC XBRL · Ratios · WACC/EVA · Segments · Risks · FY2027 Forecast</p>
</header>
<div class="container">
{validation_banner}
<div class="kpi-grid">
  <div class="kpi"><div class="label">FY2026 Revenue</div><div class="value">{fmt_b(rev26)}</div><div class="delta">{fmt_signed(rev_growth_26, 1, "%")} vs FY2025</div></div>
  <div class="kpi green"><div class="label">FY2026 Net Income</div><div class="value">{fmt_b(net26)}</div><div class="delta">{fmt_signed(net_growth_26, 1, "%")} vs FY2025</div></div>
  <div class="kpi green"><div class="label">Gross Margin</div><div class="value">{fmt_pct(gm26)}</div><div class="delta">Operating margin {fmt_pct(op_margin[-1])}</div></div>
  <div class="kpi green"><div class="label">ROE</div><div class="value">{fmt_pct(roe26)}</div><div class="delta">ROIC (EVA, net capital) {fmt_pct(roic[-1])}</div></div>
  <div class="kpi green"><div class="label">Debt / EBITDA</div><div class="value">{fmt_x(debt_ebitda26)}</div><div class="delta">Net cash {fmt_b(net_cash26)}</div></div>
  <div class="kpi green"><div class="label">FY2026 EVA</div><div class="value">{fmt_b(eva26)}</div><div class="delta">ROIC (EVA, net capital) − WACC spread {fmt_signed(spread26, 1, " pp")}</div></div>
  <div class="kpi orange"><div class="label">Data Center</div><div class="value">{fmt_pct(dc_share26)}</div><div class="delta">of total revenue</div></div>
  <div class="kpi orange"><div class="label">P/E (TTM)</div><div class="value">{fmt_x(pe_ttm_current, 1)}</div><div class="delta">FY2026: {fmt_x(pe_current, 1)} · current market cap {fmt_b(current_market_cap)}</div></div>
</div>

<div class="tabs" role="tablist" aria-label="Dashboard sections">
  <button class="tab-btn active" role="tab" aria-selected="true" onclick="showTab('overview', this)" id="tabbtn-overview" aria-controls="tab-overview">📈 Overview</button>
  {q_tab_button}
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('statements', this)" id="tabbtn-statements" aria-controls="tab-statements">📋 Financial Statements</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('cashflow', this)" id="tabbtn-cashflow" aria-controls="tab-cashflow">💵 Cash Flow</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('ratios', this)" id="tabbtn-ratios" aria-controls="tab-ratios">📊 Ratios</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('segments', this)" id="tabbtn-segments" aria-controls="tab-segments">🧩 Segments</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('wacc', this)" id="tabbtn-wacc" aria-controls="tab-wacc">⚖️ WACC / EVA</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('valuation', this)" id="tabbtn-valuation" aria-controls="tab-valuation">💰 Valuation</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('risks', this)" id="tabbtn-risks" aria-controls="tab-risks">⚠️ Risks</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('projection', this)" id="tabbtn-projection" aria-controls="tab-projection">{PROJ_TAB}</button>
  <button class="tab-btn" role="tab" aria-selected="false" onclick="showTab('conclusions', this)" id="tabbtn-conclusions" aria-controls="tab-conclusions">📌 Conclusions</button>
</div>
"""

    head = (
        head
        .replace("__PLOTLY_JS__", PLOTLY_JS)
        .replace("__CSS__", CSS)
    )

    body = f"""
<!-- TAB: OVERVIEW -->
<div id="tab-overview" class="tab-content active" role="tabpanel" aria-labelledby="tabbtn-overview">
  <h2>Executive Summary — Key Charts</h2>
  {q_overview_banner}
  <div class="grid2">
    <div class="card"><div id="chart1"></div></div>
    <div class="card"><div id="chart2"></div></div>
  </div>
  <div class="grid2" style="margin-top:18px">
    <div class="card"><div id="chart3"></div></div>
    <div class="card"><div id="chart4"></div></div>
  </div>
  <div class="ok"><b>Executive read:</b> NVDA grew from {fmt_b(revenue[0])} to {fmt_b(rev26)} in revenue (CAGR {fmt_pct(cagr_rev)}), with a gross margin of {fmt_pct(gm26)} and ROIC (EVA, net capital) of {fmt_pct(roic[-1])} versus a WACC of {fmt_pct(wacc[-1])}. It generates an EVA of {fmt_b(eva26)} and has net cash of {fmt_b(net_cash26)}. The main risk is concentration: Data Center already represents {fmt_pct(dc_share26)} of revenue.</div>
</div>

{q_tab_html}

<!-- TAB: FINANCIAL STATEMENTS -->
<div id="tab-statements" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-statements" aria-hidden="true">
  <h2>Income Statement (USD millions)</h2>
  {table_er}
  <h2>Balance Sheet (USD millions)</h2>
  {table_bg}
  <h2>Balance Sheet Components (USD millions)</h2>
  {table_comp}
  <div class="note">Non-marketable equity is included in "Other assets" in FY2022–FY2024 and shown as a separate line in FY2025–FY2026. The component sum reconciles to "Other non-current assets" every year.</div>
  <h2>Non-Current Liabilities Components (USD millions)</h2>
  {table_liab_comp}
  {data_notes}
  <div class="note"><b>Methodology notes:</b> FY = NVIDIA fiscal year (ends in late January). Figures are in USD millions. "Other non-current assets" includes operating leases, deferred tax, non-marketable equity investments and other assets. The FY2026 "Marketable securities" line uses the issuer-specific XBRL tag (MarketableSecuritiesAndEquitySecuritiesFVNI). Shares and EPS are normalized for the 10:1 split in June 2024.</div>
</div>

<!-- TAB: CASH FLOW -->
<div id="tab-cashflow" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-cashflow" aria-hidden="true">
  <h2>Cash Flow (Indirect Method)</h2>
  <div class="card"><div id="chart9"></div></div>
  {table_fl}
  <h3>Key takeaways</h3>
  <ul>
    <li><b>FY2026:</b> CFO of {fmt_b(cfo[-1])}, capex of {fmt_b(capex[-1])} and FCF of {fmt_b(fcf[-1])}. Net cash rises to {fmt_b(net_cash26)}.</li>
    <li><b>Capital returned:</b> share repurchases of {fmt_b(buybacks[-1])} and dividends of {fmt_b(dividends[-1])} in FY2026.</li>
    <li><b>Cash flow quality:</b> FCF comfortably exceeds capex; growth is funded with internal cash, not debt.</li>
    <li><b>Risk:</b> strong cash generation depends on the AI investment cycle continuing.</li>
  </ul>
  <div class="ok"><b>Conclusion:</b> NVDA is a cash-generating machine: it funds capex, buybacks and dividends from CFO while still accumulating net cash. The risk is not liquidity, but demand sustainability.</div>
</div>

<!-- TAB: RATIOS -->
<div id="tab-ratios" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-ratios" aria-hidden="true">
  <h2>Liquidity Ratios</h2>
  {table_liq}
  <div class="card"><div id="chart5"></div></div>
  <h2>Solvency Ratios</h2>
  {table_sol}
  <div class="card"><div id="chart6"></div></div>
  <div class="note">A negative net debt / EBITDA indicates net cash: the company holds more cash and marketable securities than financial debt.</div>
  <h2>Profitability Ratios</h2>
  {table_rent}
  <div class="card"><div id="chart7"></div></div>
  <h2>Efficiency Ratios</h2>
  {table_ef}
  <div class="card"><div id="chart8"></div></div>
  <div class="note">Reference values are indicative for an asset-light semiconductor company; they do not replace a comparable-company analysis.</div>
</div>

<!-- TAB: SEGMENTS -->
<div id="tab-segments" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-segments" aria-hidden="true">
  <h2>Revenue by Market (USD millions)</h2>
  <div class="card"><div id="chart11"></div></div>
  {table_seg}
  <h3>Market dynamics</h3>
  {table_seg_growth}
  <h3>Key takeaways</h3>
  <ul>
    <li><b>Data Center:</b> grew from {fmt_pct(dc_share[0])} of revenue in FY2022 to {fmt_pct(dc_share[-1])} in FY2026. It is the growth engine and the main source of concentration.</li>
    <li><b>Gaming:</b> grew in absolute terms but lost relative weight (from {fmt_pct(pct(segments['Gaming'][0], revenue[0]))} to {fmt_pct(pct(segments['Gaming'][-1], revenue[-1]))}).</li>
    <li><b>Automotive and ProViz:</b> small but growing markets; they are the natural diversification path.</li>
    <li><b>Risk:</b> a fall in AI infrastructure spending would directly affect {fmt_pct(dc_share[-1])} of the business.</li>
  </ul>
  <div class="alert"><b>Conclusion:</b> Data Center concentration explains current profitability and, at the same time, NVDA's central strategic risk.</div>
</div>

<!-- TAB: WACC -->
<div id="tab-wacc" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-wacc" aria-hidden="true">
  <h2>WACC and EVA (FY2022–FY2026)</h2>
  <div class="note"><b>Parameters:</b> Rf 4.5% · Market risk premium 5.5% · Beta 1.7 · Ke = 4.5% + 1.7 × 5.5% = 13.85% · Tax rate 21% · Kd = interest expense / average debt × (1 − 21%). Market capitalization: {escape(str(market_cap_source))}. The WACC weights use {fmt_b(market_value[-1])} (the source shown here); the Valuation tab uses the current price ({fmt_b(current_market_cap)}). The difference is immaterial at NVIDIA's debt level (D/V below 1%).</div>
  {table_wacc}
  {table_eva}
  <div class="card"><div id="chart4b"></div></div>
  <div class="ok"><b>Conclusion:</b> NVDA creates economic value in all five years: ROIC (EVA, net capital) well above WACC and positive, growing EVA. WACC is dominated by the cost of equity because debt is marginal (D/V below 1%).</div>
  <div class="note"><b>Note:</b> EVA uses invested capital = equity + debt − cash and marketable securities. Market capitalization comes from the SEC's EntityPublicFloat (end of the second fiscal quarter); if you add data/nvda_market_cap.csv with fiscal_year,market_cap_usd, the script uses exact market capitalization.</div>
</div>

<!-- TAB: VALUATION -->
<div id="tab-valuation" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-valuation" aria-hidden="true">
  <h2>Valuation — Is NVDA Overvalued or Undervalued?</h2>
  <div class="kpi-grid">
    <div class="kpi"><div class="label">Current Price</div><div class="value">{fmt_price(current_price)}</div><div class="delta">{price_date} · {price_source}</div></div>
    <div class="kpi green"><div class="label">Fair Value Base</div><div class="value">{fmt_price(fair_base)}</div><div class="delta">Range {fmt_price(fair_low)} – {fmt_price(fair_high)}</div></div>
    <div class="kpi orange"><div class="label">Verdict</div><div class="value">{verdict}</div><div class="delta">vs base {fmt_signed(upside_base, 1, "%")}</div></div>
    <div class="kpi red"><div class="label">DCF Base</div><div class="value">{fmt_price(dcf_base)}</div><div class="delta">Conservative FCFF</div></div>
  </div>
  <div class="card"><div id="chart12"></div></div>
  <h3>Valuation summary</h3>
  {table_val}
  <h3>Relative valuation</h3>
  {table_rel}
  <h3>DCF scenarios</h3>
  {table_dcf}
  <h3>Reverse DCF — what the current price implies</h3>
  {table_reverse}
  <div class="note"><b>How to read this:</b> the relative valuation is the primary range (35–45x P/E (FY), 30–40x EV/EBITDA (FY)). The central fair value is {fmt_price(fair_base)}; the low end {fmt_price(fair_low)} is the margin-of-safety reference. The DCF is a conservative 10-year FCFF model with margin compression and a 13.8% WACC; it is a downside anchor, not the base target. {valuation_position} To justify it at a 13.8% WACC, terminal growth would need to be about {fmt_pct(reverse_g)} forever, or the WACC would need to be about {fmt_pct(reverse_wacc)} at 3% terminal growth.</div>
  <div class="note"><b>Q3 FY2027 note:</b> the multiples use FY2026 EPS, EBITDA and FCF. The 9M FY2027 run-rate is materially higher, so the relative valuation is conservative; the Q3 FY2027 tab shows the updated metrics.</div>
  <div class="alert"><b>Not investment advice.</b> This is an independent, model-based analysis for educational purposes. Valuations are highly sensitive to growth, margins, WACC and terminal assumptions. Do your own research.</div>
</div>

<!-- TAB: RISKS -->
<div id="tab-risks" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-risks" aria-hidden="true">
  <h2>Financial and Strategic Risk Matrix</h2>
  {table_risks}
  <h2>Mitigation Strategies</h2>
  {table_mit}
  <h3>Methodologies applied</h3>
  <ul>
    <li>Ratio and trend analysis FY2022–FY2026.</li>
    <li>Altman Z-Score: {fmt_num(z_book[-1])} on book equity and {fmt_num(z_market[-1])} on market capitalization (safe zone in both cases).</li>
    <li>WACC and market capitalization sensitivity analysis.</li>
    <li>Stress testing of the AI capex cycle and revenue concentration.</li>
    <li>Covenant analysis: Debt/EBITDA, ICR and liquidity.</li>
    <li>Probability × Impact matrix and mitigation plan.</li>
  </ul>
  <div class="note">Altman Z is calibrated for manufacturers; NVDA is asset-light and its market cap is far above book value, so the market-based Z is not very informative. The book-equity Z is shown as a conservative reference.</div>
</div>

<!-- TAB: FORECAST -->
<div id="tab-projection" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-projection" aria-hidden="true">
  <h2>{PROJ_HEADING}</h2>
  <div class="card"><div id="chart10"></div></div>
  {table_proj}
  <h3>Key assumptions</h3>
  <ul>{PROJ_ASSUMPTIONS}</ul>
  <h3>Sensitivity analysis</h3>
  {table_sens}
  <h3>Budget control KPIs</h3>
  {table_kpi}
  <h3>Forecast methodologies</h3>
  <ul>
    <li><b>3+9 forecast:</b> 3 closed months + 9 projected, with margin and capex review.</li>
    <li><b>Rolling forecast:</b> monthly update of a 12-month rolling horizon.</li>
    <li><b>Driver-based:</b> volume, price, mix and unit cost by market.</li>
    <li><b>Multiple scenarios:</b> base, optimistic and pessimistic.</li>
    <li><b>Cash flow forecasting:</b> weekly/monthly given sensitivity to the AI cycle.</li>
  </ul>
  <div class="note">Illustrative forecast, not analyst consensus. Base: {PROJ_NOTE}. Adjust the assumptions in <code>nvda_dashboard.py</code>.</div>
</div>

<!-- TAB: CONCLUSIONS -->
<div id="tab-conclusions" class="tab-content" role="tabpanel" aria-labelledby="tabbtn-conclusions" aria-hidden="true">
  <h2>Conclusions</h2>
  {table_conc}
  <div class="ok">
    <b>Verdict:</b> NVIDIA creates economic value on a massive scale, with net cash and extraordinary margins. Its risk is not solvency but Data Center concentration, dependence on TSMC/HBM, export controls and sensitivity to the AI capex cycle.
  </div>
  <h2>Prioritized recommendations</h2>
  {table_rec}
  <h3>Trend summary</h3>
  {table_trend}
</div>
</div>
<footer>Independent analysis for educational purposes; not investment advice. Code MIT · Content CC BY 4.0 · Data: SEC XBRL (companyfacts + 10-K + 10-Q) · NVIDIA Corporation (NVDA) · FY2022–FY2026 + Q3 FY2027 · Self-contained HTML</footer>
"""


    charts_js = ""
    for key, fig in figs.items():
        fig_dict = json.loads(fig.to_json())
        charts_js += f"var {key} = {json.dumps(fig_dict, ensure_ascii=False)};\n"

    plot_calls = ""
    for key in figs:
        plot_calls += f"Plotly.newPlot('{key}', {key}.data, {key}.layout, {{responsive: true}});\n"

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
    document.querySelectorAll('#tab-' + id + ' [id^="chart"]').forEach(el => {
      if (el.data) Plotly.Plots.resize(el);
    });
  }, 50);
}
"""
        + plot_calls
        + """
window.addEventListener('resize', () => {
  document.querySelectorAll('[id^="chart"]').forEach(el => {
    if (el.data) Plotly.Plots.resize(el);
  });
});
document.querySelectorAll('.tabs .tab-btn').forEach(function (el, idx, all) {
  el.addEventListener('keydown', function (event) {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    var next = event.key === 'ArrowRight' ? (idx + 1) % all.length : (idx - 1 + all.length) % all.length;
    all[next].focus();
    all[next].click();
  });
});
</script>
</body>
</html>
"""
    )

    html = head + body + script

    return html


def render(
    data_dir: Path | str | None = None,
    out_path: Path | str | None = None,
    price_path: Path | str | None = None,
) -> Path:
    """Render NVDA from normalized JSON files."""
    data_dir = Path(data_dir) if data_dir else paths.DATA_DIR
    out_path = Path(out_path) if out_path else paths.dashboard_path("NVDA")
    annual_path = data_dir / "nvda_fy.json"
    quarters_path = data_dir / "nvda_quarters.json"
    if not annual_path.exists():
        raise SystemExit(
            f"Missing {annual_path}. Run: python -m mag7.cli fetch NVDA --refresh"
        )
    D = json.loads(annual_path.read_text(encoding="utf-8"))
    Q = (
        json.loads(quarters_path.read_text(encoding="utf-8"))
        if quarters_path.exists()
        else None
    )
    html = build_dashboard(D, Q, price_path or data_dir / "nvda_price.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    charts = html.count('id="chart')
    print(f"✅ Dashboard generated: {out_path}")
    print(f"📊 {charts} charts across {len(D['fiscal_years'])} fiscal years")
    print(f"📦 Size: {out_path.stat().st_size / 1e6:.1f} MB")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the NVIDIA dashboard")
    parser.add_argument("--data-dir", type=Path, default=paths.DATA_DIR)
    parser.add_argument("--output", type=Path, default=paths.dashboard_path("NVDA"))
    parser.add_argument("--price", type=Path, default=None)
    args = parser.parse_args(argv)
    render(args.data_dir, args.output, args.price)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
