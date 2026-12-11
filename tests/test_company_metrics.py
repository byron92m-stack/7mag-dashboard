"""Tests for the canonical derived-metric module."""

from __future__ import annotations

import pytest

from mag7.analytics.company_metrics import (
    TTMValue,
    ebitda,
    enterprise_value,
    eps_from_net,
    ev_ebitda,
    fcf,
    fcf_yield,
    latest_balance,
    net_cash,
    nopat,
    pe,
    roic_gross_capital,
    ttm_value,
)


def test_ttm_value_uses_ytd_when_10q_is_newer() -> None:
    result = ttm_value(100.0, 30.0, 20.0, "2025-12-31", "2026-03-31")
    assert result == TTMValue(110.0, "TTM", "2025-12-31", "2026-03-31", False)


def test_ttm_value_falls_back_when_10k_is_newer() -> None:
    result = ttm_value(100.0, 30.0, 20.0, "2026-09-30", "2026-06-30")
    assert result.value == 100.0
    assert result.basis == "FY"
    assert result.fallback is False


def test_ttm_value_falls_back_visibly_when_prior_ytd_is_missing() -> None:
    result = ttm_value(100.0, 30.0, None, "2025-12-31", "2026-03-31")
    assert result.value == 100.0
    assert result.basis == "FY"
    assert result.fallback is True


def test_latest_balance_prefers_newer_10q() -> None:
    fy = {"cash": [10.0], "total_debt": [2.0]}
    q = {"cash": [11.0, 12.0], "total_debt": [1.0, 1.5]}
    balance, date = latest_balance(fy, q, "2025-12-31", "2026-03-31")
    assert date == "2026-03-31"
    assert balance["cash"] == 12.0
    assert balance["total_debt"] == 1.5


def test_latest_balance_uses_fy_when_10k_is_newer() -> None:
    fy = {"cash": [10.0], "total_debt": [2.0]}
    q = {"cash": [11.0], "total_debt": [1.0]}
    balance, date = latest_balance(fy, q, "2026-09-30", "2026-06-30")
    assert date == "2026-09-30"
    assert balance["cash"] == 10.0
    assert balance["total_debt"] == 2.0


def test_net_cash_includes_marketable_securities_and_current_debt() -> None:
    balance = {
        "cash": 10.0,
        "marketable_securities_current": 5.0,
        "marketable_securities_noncurrent": 2.0,
        "short_term_investments": 1.0,
        "debt_current": 3.0,
        "debt_noncurrent": 4.0,
        "commercial_paper": 1.0,
    }
    assert net_cash(balance) == 10.0


def test_net_cash_prefers_reported_total_debt_and_marketable_total() -> None:
    balance = {
        "cash": 10.0,
        "marketable_total": 8.0,
        "marketable_securities_current": 5.0,
        "total_debt": 6.0,
        "debt_current": 3.0,
        "debt_noncurrent": 4.0,
    }
    assert net_cash(balance) == 12.0


def test_ebitda_fcf_eps_and_multiples() -> None:
    assert ebitda(100.0, 20.0) == 120.0
    assert ebitda(None, 20.0) is None
    assert fcf(150.0, 40.0) == 110.0
    assert fcf(None, 40.0) is None
    assert eps_from_net(120.0, 40.0) == 3.0
    assert pe(60.0, 3.0) == 20.0
    assert enterprise_value(500.0, 50.0) == 450.0
    assert ev_ebitda(450.0, 120.0) == pytest.approx(3.75, rel=1e-9)
    assert fcf_yield(110.0, 500.0) == pytest.approx(22.0, rel=1e-9)


def test_roic_gross_capital_uses_nopat_and_total_capital() -> None:
    # NOPAT = 100 * 0.79 = 79; capital = 200 + 50 = 250.
    assert nopat(100.0) == 79.0
    assert roic_gross_capital(79.0, 200.0, 50.0) == pytest.approx(31.6, rel=1e-9)


def test_missing_inputs_return_none() -> None:
    assert net_cash({}) is None
    assert eps_from_net(None, 40.0) is None
    assert pe(60.0, None) is None
    assert enterprise_value(None, 50.0) is None
    assert ev_ebitda(None, 120.0) is None
    assert fcf_yield(None, 500.0) is None
    assert roic_gross_capital(79.0, None, 50.0) is None


def test_company_renderer_uses_canonical_ttm_adapter(monkeypatch, tmp_path) -> None:
    from mag7.render import company as company_render

    calls = []
    original = company_render.ttm_from_reports

    def spy(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(company_render, "ttm_from_reports", spy)
    company_render.render("AAPL", out_path=tmp_path / "aapl.html")
    assert calls


def test_comparison_uses_canonical_ttm_adapter(monkeypatch) -> None:
    from mag7.analytics import compare

    calls = []
    original = compare.ttm_from_reports

    def spy(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(compare, "ttm_from_reports", spy)
    compare.build_comparison()
    assert calls


def test_latest_shares_uses_the_newer_report() -> None:
    from mag7.analytics.company_metrics import latest_shares

    assert latest_shares(100.0, 90.0, "2026-09-26", "2026-06-27") == 100.0
    assert latest_shares(100.0, 90.0, "2026-09-26", "2026-12-31") == 90.0
    assert latest_shares(100.0, None, "2026-09-26", "2026-12-31") == 100.0
    assert latest_shares(100.0, -1.0, "2026-09-26", "2026-12-31") == 100.0


def test_ttm_from_reports_uses_last_non_none_annual_point() -> None:
    from mag7.analytics.company_metrics import ttm_from_reports

    annual = {
        "fiscal_year_ends": ["2026-09-30"],
        "income": {"net_income": [10.0, 20.0, None]},
    }
    quarter = {
        "latest_10q": {"end": "2026-12-31"},
        "ytd_income": {"net_income": 5.0},
        "prior_year": {"ytd_income": {"net_income": 2.0}},
    }
    result = ttm_from_reports(annual, quarter, "income", "net_income")
    assert result.value == pytest.approx(23.0, rel=1e-9, abs=1e-6)
    assert result.basis == "TTM"


def test_ttm_from_reports_without_quarter_uses_fy() -> None:
    from mag7.analytics.company_metrics import ttm_from_reports

    annual = {
        "fiscal_year_ends": ["2026-09-30"],
        "income": {"net_income": [10.0, 20.0, None]},
    }
    result = ttm_from_reports(annual, None, "income", "net_income")
    assert result.value == pytest.approx(20.0, rel=1e-9, abs=1e-6)
    assert result.basis == "FY"


def test_latest_shares_date_matches_the_selected_count() -> None:
    from mag7.analytics.company_metrics import latest_shares_date

    assert latest_shares_date("2026-09-26", "2026-06-27", 90.0) == "2026-09-26"
    assert latest_shares_date("2026-09-26", "2026-12-31", 90.0) == "2026-12-31"
    assert latest_shares_date("2026-09-26", "2026-12-31", None) == "2026-09-26"
    assert latest_shares_date("2026-09-26", "2026-12-31", -1.0) == "2026-09-26"
