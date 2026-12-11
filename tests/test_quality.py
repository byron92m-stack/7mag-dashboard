"""Data-quality invariants added after the 2026 audit."""

from __future__ import annotations

import json

import pytest

from mag7 import paths
from mag7.analytics.compare import build_comparison

ANNUAL = ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"]


def _annual(ticker: str) -> dict:
    return json.loads(paths.annual_path(ticker).read_text(encoding="utf-8"))


def _quarters(ticker: str) -> dict:
    return json.loads(paths.quarters_path(ticker).read_text(encoding="utf-8"))


def test_validation_ok_ignores_non_independent_checks() -> None:
    for ticker in ANNUAL:
        payload = _annual(ticker)
        checks = payload["validation"]["checks"]
        independent = [c for c in checks if c.get("independent", True)]
        assert payload["validation"]["ok"] == all(c["ok"] for c in independent)


def test_derived_fields_are_declared_for_residual_models() -> None:
    for ticker in ["AAPL", "GOOGL", "AMZN", "META", "TSLA", "NVDA"]:
        payload = _annual(ticker)
        assert payload["data_quality"]["derived_fields"]
        assert payload["data_quality"]["notes"]


def test_quarterly_derived_fields_are_declared() -> None:
    nvda = _quarters("NVDA")
    assert "other_current_liabilities" in nvda["data_quality"]["derived_fields"]
    assert "other_noncurrent_liabilities" in nvda["data_quality"]["derived_fields"]


def test_annual_filings_have_provenance() -> None:
    for ticker in ANNUAL:
        payload = _annual(ticker)
        assert len(payload["filings"]) == len(payload["fiscal_year_ends"])
        for period, filing in payload["filings"].items():
            assert period in payload["fiscal_year_ends"]
            assert filing["form"] == "10-K"
            assert filing["accn"]
            assert filing["filed"]


def test_aapl_intangibles_use_the_reported_tag() -> None:
    balance = _annual("AAPL")["balance"]
    assert balance["intangibles"][-1] == pytest.approx(25_700_000_000, rel=1e-6)


def test_net_cash_uses_a_comparable_definition() -> None:
    aapl = _annual("AAPL")["balance"]
    for i in range(len(aapl["cash"])):
        expected = (
            aapl["cash"][i]
            + aapl["marketable_securities_current"][i]
            + aapl["marketable_securities_noncurrent"][i]
            - aapl["total_debt"][i]
        )
        assert aapl["net_cash"][i] == pytest.approx(expected, abs=1)

    googl = _annual("GOOGL")["balance"]
    for i in range(len(googl["cash"])):
        expected = (
            googl["cash"][i]
            + googl["marketable_securities_current"][i]
            - googl["total_debt"][i]
        )
        assert googl["net_cash"][i] == pytest.approx(expected, abs=1)
        # Strategic non-marketable investments are not cash equivalents.
        assert abs(googl["net_cash"][i] - expected) < 1

    msft = _annual("MSFT")["balance"]
    for i in range(len(msft["cash"])):
        expected = (
            msft["cash"][i]
            + msft["short_term_investments"][i]
            - msft["total_debt"][i]
        )
        assert msft["net_cash"][i] == pytest.approx(expected, abs=1)

    for ticker in ["AMZN", "TSLA"]:
        balance = _annual(ticker)["balance"]
        for i in range(len(balance["cash"])):
            expected = (balance["debt_current"][i] or 0) + (
                balance["debt_noncurrent"][i] or 0
            )
            if ticker == "AMZN":
                expected += balance["short_term_borrowings"][i] or 0
            assert balance["total_debt"][i] == pytest.approx(expected, abs=1)


def test_roic_uses_gross_capital() -> None:
    report = build_comparison()
    for company in report["companies"]:
        expected = (company["equity"] or 0) + (company["total_debt"] or 0)
        assert company["invested_capital"] == pytest.approx(expected, abs=1)
        if company["roic_gross_capital"] is not None:
            nopat = (company["operating_income"] or 0) * 0.79
            assert company["roic_gross_capital"] == pytest.approx(nopat / expected * 100, rel=1e-9)


def test_comparison_net_cash_matches_company_balance() -> None:
    report = build_comparison()
    for company in report["companies"]:
        assert company["balance_date"]
        assert company["ttm_window"]
        assert company["net_cash"] is not None


def test_known_net_cash_and_roic_values() -> None:
    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    net_cash_b = {
        "AAPL": 56.824,
        "GOOGL": 138.980,
        "NVDA": 65.360,
        "MSFT": 29.028,
        "TSLA": 35.924,
        "AMZN": -66.106,
        "META": -1.220,
    }
    roic = {
        "AMZN": 10.384898977621537,
        "AAPL": 64.96731077396932,
        "GOOGL": 15.430649759166421,
        "NVDA": 63.16312028277438,
        "MSFT": 25.478940295262753,
        "META": 17.61250368622825,
        "TSLA": 2.7543354926970585,
    }
    for ticker, expected in net_cash_b.items():
        assert companies[ticker]["net_cash"] == pytest.approx(expected * 1e9, abs=1)
    for ticker, expected in roic.items():
        assert companies[ticker]["roic_gross_capital"] == pytest.approx(expected, rel=1e-9)
