"""Shared rendering helpers for third-party market estimates."""

from __future__ import annotations

from mag7.analytics.metrics import fmt_eps, fmt_signed, fmt_x


def market_rows(market: dict | None) -> list[list[str]]:
    if not market:
        return []
    forward = market.get("forward") or {}
    fy = forward.get("fy") or "forward"
    years = market.get("pe_median_years_used") or 0
    history_n = len(market.get("pe_history") or [])
    if history_n and years == history_n:
        median_label = f"5Y median P/E (FY-end, {years} yrs)"
    elif years:
        median_label = f"5Y median P/E (FY-end, {years} positive yrs)"
    else:
        median_label = "5Y median P/E (FY-end)"
    ytd = market.get("ytd") or {}
    return [
        [f"Forward P/E (consensus {fy})", fmt_x(market.get("forward_pe"), 1)],
        [f"Forward EPS (consensus {fy})", fmt_eps(forward.get("eps"))],
        [median_label, fmt_x(market.get("pe_median_5y"), 1)],
        [
            f"YTD price return (as of {market.get('price_as_of', '—')})",
            fmt_signed(ytd.get("return_pct"), 1, "%"),
        ],
        ["Market data as of", str(market.get("price_as_of") or "—")],
        ["Market snapshot fetched", str(market.get("fetched_at") or "—")],
        ["Estimates source", str(forward.get("source") or "—")],
        ["Historical price source", str(market.get("history_source") or "—")],
    ]


def market_note_html() -> str:
    return (
        '<div class="note"><b>Market estimates:</b> third-party market data from Nasdaq, '
        "not SEC XBRL. Forward EPS is analyst consensus; 5Y median P/E uses fiscal-year-end "
        "split-adjusted closes and diluted EPS, excluding non-positive years; YTD is a price "
        "return. Not investment advice.</div>"
    )
