#!/usr/bin/env python3
"""Fetch third-party market estimates and historical prices.

The dashboard's core figures come from SEC XBRL. This module adds a separate
market snapshot from Nasdaq: consensus forward EPS, split-adjusted historical
closes and the prior-year-end close used for YTD returns.
"""

from __future__ import annotations

import calendar
import csv
import json
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from mag7 import paths
from mag7.analytics.market_metrics import (
    PePoint,
    forward_pe,
    pe_median,
    ytd_return,
)
from mag7.config import get_company

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36"
)
ANALYST_URL = "https://api.nasdaq.com/api/analyst/{ticker}/earnings-forecast"
HISTORY_URL = (
    "https://api.nasdaq.com/api/quote/{ticker}/historical"
    "?assetclass=stocks&fromdate={start}&limit=5000&todate={end}"
)


def _get_json(url: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _parse_mdy(raw: str) -> str:
    month, day, year = raw.split("/")
    return f"{year}-{int(month):02d}-{int(day):02d}"


def _parse_fiscal_end(label: str) -> str:
    month_name, year = label.split()
    month = list(calendar.month_abbr).index(month_name)
    day = calendar.monthrange(int(year), month)[1]
    return f"{year}-{month:02d}-{day:02d}"


def _last_close_on_or_before(
    history: list[tuple[str, float]], target: str
) -> tuple[str, float] | None:
    best = None
    for day, close in history:
        if day <= target:
            best = (day, close)
        else:
            break
    return best


def _round(value: float | None, digits: int = 4) -> float | None:
    return round(value, digits) if value is not None else None


def build_market_payload(
    ticker: str,
    annual: dict,
    price_row: dict,
    forecast_rows: list[dict],
    history: list[tuple[str, float]],
    fetched_at: str,
) -> dict:
    """Build the committed market snapshot from fetched inputs."""
    latest_fy_end = annual["fiscal_year_ends"][-1]
    chosen = None
    for row in forecast_rows:
        if _parse_fiscal_end(row["fiscalEnd"]) > latest_fy_end:
            chosen = row
            break

    forward = None
    forward_value = None
    if chosen is not None:
        forward_value = float(chosen["consensusEPSForecast"])
        fiscal_end = _parse_fiscal_end(chosen["fiscalEnd"])
        year = fiscal_end[:4]
        forward = {
            "fy": f"FY{year}E",
            "fiscal_end_label": chosen["fiscalEnd"],
            "fiscal_year_end": fiscal_end,
            "eps": forward_value,
            "analysts": chosen.get("noOfEstimates"),
            "source": "Nasdaq analyst earnings forecast",
        }

    price = float(price_row["price"])
    as_of = price_row["as_of"]

    history_points: list[PePoint] = []
    pe_rows: list[dict] = []
    for fy, fy_end, eps in zip(
        annual["fiscal_years"],
        annual["fiscal_year_ends"],
        annual["income"]["eps_diluted"],
    ):
        last = _last_close_on_or_before(history, fy_end)
        close = last[1] if last else None
        price_date = last[0] if last else None
        eps_value = float(eps) if eps is not None else None
        pe_value = (
            close / eps_value
            if close is not None and eps_value is not None and eps_value > 0
            else None
        )
        history_points.append(
            PePoint(fy, fy_end, price_date, close, eps_value, pe_value)
        )
        pe_rows.append(
            {
                "fy": fy,
                "fiscal_year_end": fy_end,
                "price_date": price_date,
                "close": _round(close, 4),
                "eps": _round(eps_value, 2),
                "pe": _round(pe_value, 4),
            }
        )

    median, years_used = pe_median(history_points)
    prior_year_end = f"{int(as_of[:4]) - 1}-12-31"
    prior_close = _last_close_on_or_before(history, prior_year_end)
    return_pct = ytd_return(price, prior_close[1] if prior_close else None)

    return {
        "ticker": ticker,
        "price_as_of": as_of,
        "price": price,
        "price_source": price_row.get("source", "CSV"),
        "forward": forward,
        "forward_pe": _round(forward_pe(price, forward_value)),
        "pe_history": pe_rows,
        "pe_median_5y": _round(median),
        "pe_median_years_used": years_used,
        "history_source": "Nasdaq historical prices (split-adjusted close)",
        "ytd": {
            "as_of": as_of,
            "prior_year_end": prior_year_end,
            "prior_year_end_date": prior_close[0] if prior_close else None,
            "prior_year_end_close": _round(prior_close[1], 2) if prior_close else None,
            "return_pct": _round(return_pct),
        },
        "fetched_at": fetched_at,
    }


def fetch_market(ticker: str) -> int:
    company = get_company(ticker)
    annual = json.loads(paths.annual_path(company.ticker).read_text(encoding="utf-8"))
    price_path = paths.price_path(company.ticker)
    with price_path.open(newline="", encoding="utf-8") as handle:
        price_row = next(csv.DictReader(handle))

    forecast = _get_json(ANALYST_URL.format(ticker=company.ticker))
    forecast_rows = (
        (forecast.get("data") or {}).get("yearlyForecast", {}).get("rows") or []
    )

    start_date = (
        date.fromisoformat(annual["fiscal_year_ends"][0]) - timedelta(days=60)
    )
    end_date = date.fromisoformat(price_row["as_of"]) + timedelta(days=1)
    history_payload = _get_json(
        HISTORY_URL.format(
            ticker=company.ticker,
            start=start_date.isoformat(),
            end=end_date.isoformat(),
        )
    )
    rows = (
        (history_payload.get("data") or {})
        .get("tradesTable", {})
        .get("rows")
        or []
    )
    history = sorted(
        (
            _parse_mdy(row["date"]),
            float(row["close"].replace("$", "").replace(",", "")),
        )
        for row in rows
    )

    payload = build_market_payload(
        company.ticker,
        annual,
        price_row,
        forecast_rows,
        history,
        fetched_at=date.today().isoformat(),
    )
    out = paths.market_path(company.ticker)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {out}")
    print(
        f"{company.ticker} price {payload['price']} · "
        f"forward PE {payload['forward_pe']} · "
        f"5Y median PE {payload['pe_median_5y']} · "
        f"YTD {payload['ytd']['return_pct']}%"
    )
    return 0
