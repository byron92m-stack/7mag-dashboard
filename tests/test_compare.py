"""Tests for the Mag7 TTM comparison."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from mag7 import paths
from mag7.analytics.compare import TICKERS, build_comparison
from mag7.render.compare import render


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
        assert company["fcf"] is not None
        assert company["period_end"]
        assert company["ttm_basis"]
        assert len(company["strengths"]) == 3
        assert len(company["weaknesses"]) == 3
        assert len(company["risks"]) == 3
        assert len(company["opportunities"]) == 3


def test_ttm_formulas_for_known_companies() -> None:
    report = build_comparison()
    companies = {company["ticker"]: company for company in report["companies"]}
    # AAPL uses the FY2026 10-K directly; the others add current YTD minus prior YTD.
    assert companies["AAPL"]["revenue"] == pytest.approx(478_834_000_000, rel=1e-6)
    assert companies["NVDA"]["revenue"] == pytest.approx(361_784_000_000, rel=1e-3)
    assert companies["AMZN"]["revenue"] == pytest.approx(797_500_000_000, rel=1e-3)
    assert companies["MSFT"]["revenue"] == pytest.approx(346_400_000_000, rel=1e-3)
    assert companies["AMZN"]["fcf"] < 0


def test_comparison_html_builds_and_is_deterministic(tmp_path: Path) -> None:
    output = tmp_path / "compare.html"
    render(output, write_data=False)
    html = output.read_text(encoding="utf-8")
    assert "Mag7 Comparison" in html
    assert "Strengths" in html
    assert "Conclusions" in html
    assert "Rule of 40" in html
    assert _sha256(output) == _sha256(paths.comparison_dashboard_path())


def test_render_can_skip_data_write(tmp_path: Path) -> None:
    data_path = paths.comparison_data_path()
    before = data_path.read_bytes()
    render(tmp_path / "compare.html", write_data=False)
    assert data_path.read_bytes() == before
