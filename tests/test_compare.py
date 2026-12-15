"""Tests for the Mag7 TTM comparison."""

from __future__ import annotations

from pathlib import Path

import pytest

from mag7 import paths
from mag7.analytics.compare import TICKERS, build_comparison
from mag7.render.compare import render


def test_comparison_has_seven_companies_and_ttm_metrics() -> None:
    report = build_comparison()
    assert "generated_at" not in report
    companies = {company["ticker"]: company for company in report["companies"]}
    assert set(companies) == set(TICKERS)
    assert len(companies) == 7
    for ticker in TICKERS:
        company = companies[ticker]
        assert company["revenue"] and company["revenue"] > 0
        assert company["net_income"] is not None
        assert company["fcf_ttm"] is not None
        assert company["balance_date"]
        assert company["ttm_window"]
        assert len(company["strengths"]) == 3
        assert len(company["weaknesses"]) == 3
        assert len(company["risks"]) == 3
        assert len(company["opportunities"]) == 3


def test_ttm_formulas_for_known_companies() -> None:
    report = build_comparison()
    companies = {company["ticker"]: company for company in report["companies"]}
    # AAPL uses the FY2026 10-K directly; the others add current YTD minus prior YTD.
    assert companies["AAPL"]["revenue"] == pytest.approx(478_834_000_000, rel=1e-9)
    assert companies["NVDA"]["revenue"] == pytest.approx(361_808_000_000, rel=1e-9)
    assert companies["AMZN"]["revenue"] == pytest.approx(797_455_000_000, rel=1e-9)
    assert companies["MSFT"]["revenue"] == pytest.approx(346_445_000_000, rel=1e-9)
    assert companies["AMZN"]["fcf_ttm"] < 0


def test_comparison_html_builds_and_is_deterministic(tmp_path: Path) -> None:
    first = tmp_path / "compare-1.html"
    second = tmp_path / "compare-2.html"
    render(first, write_data=False)
    render(second, write_data=False)
    html = first.read_text(encoding="utf-8")
    assert "Mag7 Comparison" in html
    assert "Strengths" in html
    assert "Conclusions" in html
    assert "Rule of 40" in html
    assert first.read_bytes() == second.read_bytes()


def test_render_can_skip_data_write(tmp_path: Path) -> None:
    data_path = paths.comparison_data_path()
    before = data_path.read_bytes()
    render(tmp_path / "compare.html", write_data=False)
    assert data_path.read_bytes() == before


def test_ttm_window_and_metric_basis_are_explicit() -> None:
    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    assert "9M FY2025" in companies["AMZN"]["ttm_window"]
    assert "Q1 FY2026" in companies["MSFT"]["ttm_window"]
    assert "Q3 FY2025" not in companies["AMZN"]["ttm_window"]
    assert companies["AMZN"]["metric_basis"]["revenue"] == "TTM"
    assert companies["AAPL"]["metric_basis"]["revenue"] == "FY"
    assert companies["AMZN"]["fallback_metrics"] == []


def test_eps_uses_the_latest_diluted_share_count() -> None:
    import json
    from mag7.paths import quarters_path, annual_path

    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    nvda_q = json.loads(quarters_path("NVDA").read_text(encoding="utf-8"))
    aapl_fy = json.loads(annual_path("AAPL").read_text(encoding="utf-8"))
    assert companies["NVDA"]["shares_diluted"] == nvda_q["income"]["shares_diluted"][-1]
    assert companies["AAPL"]["shares_diluted"] == aapl_fy["meta"]["shares_diluted"][-1]


def test_valuation_shows_fy_secondary() -> None:
    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    googl = companies["GOOGL"]
    assert googl["pe_fy"] is not None
    assert googl["ev_ebitda_fy"] is not None
    assert googl["fcf_yield_fy"] is not None
    assert googl["pe_fy"] != googl["pe_ttm"]


def test_comparison_exposes_basis_and_fallbacks() -> None:
    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    expected = {
        "revenue",
        "net_income",
        "operating_income",
        "ebitda_ttm",
        "ev_ebitda_ttm",
        "fcf_ttm",
        "fcf_yield_ttm",
        "pe_ttm",
        "roic_gross_capital",
    }
    for company in companies.values():
        assert expected <= set(company["metric_basis"])
        assert isinstance(company["fallback_metrics"], list)
    assert companies["AAPL"]["metric_basis"]["pe_ttm"] == "FY"
    assert companies["GOOGL"]["metric_basis"]["pe_ttm"] == "TTM"


def test_quarterly_diluted_shares_are_positive() -> None:
    import json
    from mag7.paths import quarters_path

    for ticker in ("AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"):
        quarters = json.loads(quarters_path(ticker).read_text(encoding="utf-8"))
        for value in quarters["income"]["shares_diluted"]:
            assert value is None or value > 0, f"{ticker}: {value}"


def test_share_dates_and_prior_filing_are_exposed() -> None:
    import json
    from mag7.paths import annual_path, quarters_path

    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    nvda_q = json.loads(quarters_path("NVDA").read_text(encoding="utf-8"))
    aapl_fy = json.loads(annual_path("AAPL").read_text(encoding="utf-8"))
    assert companies["NVDA"]["shares_as_of"] == nvda_q["latest_10q"]["end"]
    assert companies["AAPL"]["shares_as_of"] == aapl_fy["fiscal_year_ends"][-1]
    assert (
        companies["NVDA"]["filings"]["prior_year_10q"]["accn"]
        == nvda_q["prior_year_q3"]["accn"]
    )


def test_comparison_exposes_market_estimates() -> None:
    companies = {c["ticker"]: c for c in build_comparison()["companies"]}
    nvda = companies["NVDA"]["market"]
    assert nvda["forward_fy"] == "FY2027E"
    assert nvda["forward_pe"] == pytest.approx(13.8448, rel=1e-9, abs=1e-6)
    assert nvda["pe_median_5y"] == pytest.approx(51.2866, rel=1e-9, abs=1e-6)
    assert nvda["ytd_return_pct"] == pytest.approx(-28.7346, rel=1e-9, abs=1e-6)
    assert nvda["estimates_source"] == "Nasdaq analyst earnings forecast"
    assert companies["AMZN"]["market"]["pe_median_years_used"] == 4
