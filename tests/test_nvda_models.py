"""Unit tests for the extracted NVDA EVA, DCF and Altman models."""

from __future__ import annotations

import pytest


def _altman_inputs(**overrides):
    from mag7.analytics.altman import AltmanInputs

    base = {
        "total_assets": 1000.0,
        "total_liabilities": 400.0,
        "current_assets": 300.0,
        "current_liabilities": 100.0,
        "retained_earnings": 200.0,
        "ebit": 150.0,
        "revenue": 1200.0,
    }
    base.update(overrides)
    return AltmanInputs(**base)


def test_altman_z_matches_a_worked_example() -> None:
    from mag7.analytics.altman import altman_z

    assert altman_z(_altman_inputs(), 600.0) == pytest.approx(
        3.115, rel=1e-9, abs=1e-6
    )


def test_altman_z_returns_none_for_missing_inputs() -> None:
    from mag7.analytics.altman import altman_z

    assert altman_z(_altman_inputs(total_assets=None), 600.0) is None


def test_altman_z_returns_none_for_zero_denominators() -> None:
    from mag7.analytics.altman import altman_z

    assert altman_z(_altman_inputs(total_assets=0.0), 600.0) is None
    assert altman_z(_altman_inputs(total_liabilities=0.0), 600.0) is None


def _eva_inputs(**overrides):
    from mag7.analytics.eva import EvaInputs

    base = {
        "ebit": [100.0],
        "equity": [200.0],
        "total_debt": [100.0],
        "cash_and_securities": [50.0],
        "market_value": [500.0],
        "interest_expense": [10.0],
        "average_debt": [100.0],
        "cost_of_equity": 0.10,
        "tax_rate": 0.21,
    }
    base.update(overrides)
    return EvaInputs(**base)


def test_eva_series_matches_a_worked_example() -> None:
    from mag7.analytics.eva import build_eva

    result = build_eva(_eva_inputs())
    assert result.nopat[0] == pytest.approx(79.0, rel=1e-9, abs=1e-6)
    assert result.invested_capital[0] == pytest.approx(250.0, rel=1e-9, abs=1e-6)
    assert result.roic_net_capital[0] == pytest.approx(31.6, rel=1e-9, abs=1e-6)
    assert result.wacc[0] == pytest.approx(9.65, rel=1e-9, abs=1e-6)
    assert result.cost_of_debt[0] == pytest.approx(7.9, rel=1e-9, abs=1e-6)
    assert result.capital_charge[0] == pytest.approx(24.125, rel=1e-9, abs=1e-6)
    assert result.eva[0] == pytest.approx(54.875, rel=1e-9, abs=1e-6)
    assert result.spread[0] == pytest.approx(21.95, rel=1e-9, abs=1e-6)


def test_eva_keeps_capital_metrics_when_wacc_is_unavailable() -> None:
    from mag7.analytics.eva import build_eva

    result = build_eva(_eva_inputs(market_value=[None]))
    assert result.nopat[0] == pytest.approx(79.0, rel=1e-9, abs=1e-6)
    assert result.roic_net_capital[0] == pytest.approx(31.6, rel=1e-9, abs=1e-6)
    assert result.wacc[0] is None
    assert result.capital_charge[0] is None
    assert result.eva[0] is None
    assert result.spread[0] is None


def test_eva_handles_zero_average_debt() -> None:
    from mag7.analytics.eva import build_eva

    result = build_eva(_eva_inputs(average_debt=[0.0]))
    assert result.wacc[0] == pytest.approx(8.333333333333334, rel=1e-9)
    assert result.eva[0] == pytest.approx(58.16666666666667, rel=1e-9, abs=1e-6)


def _dcf_inputs(**overrides):
    from mag7.analytics.dcf import DcfInputs

    base = {
        "revenue": 100.0,
        "tax_rate": 0.25,
        "net_cash": 10.0,
        "shares": 10.0,
    }
    base.update(overrides)
    return DcfInputs(**base)


def _dcf_assumptions(**overrides):
    from mag7.analytics.dcf import DcfAssumptions

    base = {
        "growth": (0.10, 0.05),
        "margins": (0.20, 0.20),
        "wacc": 0.10,
        "terminal_growth": 0.02,
    }
    base.update(overrides)
    return DcfAssumptions(**base)


def test_dcf_per_share_matches_a_worked_example() -> None:
    from mag7.analytics.dcf import dcf_per_share

    assert dcf_per_share(_dcf_inputs(), _dcf_assumptions()) == pytest.approx(
        19.209659090909092, rel=1e-9, abs=1e-6
    )


def test_dcf_per_share_requires_positive_shares() -> None:
    from mag7.analytics.dcf import dcf_per_share

    assert dcf_per_share(_dcf_inputs(shares=0.0), _dcf_assumptions()) is None


def test_dcf_per_share_rejects_terminal_growth_above_wacc() -> None:
    import math

    from mag7.analytics.dcf import dcf_per_share

    value = dcf_per_share(
        _dcf_inputs(), _dcf_assumptions(terminal_growth=0.12)
    )
    assert value is not None and math.isinf(value)


def _one_year_dcf_target(wacc: float, terminal_growth: float) -> float:
    """Independently work the one-year DCF formula used by the solver tests."""
    revenue = 100.0 * 1.10
    fcff = (
        revenue * 1.0 * (1 - 0.0)
        + revenue * 0.015
        - revenue * 0.03
        - (revenue - 100.0) * 0.12
    )
    present_value = fcff / (1 + wacc)
    terminal = fcff * (1 + terminal_growth) / (wacc - terminal_growth)
    return present_value + terminal / (1 + wacc)


def test_implied_terminal_growth_matches_an_independent_worked_example() -> None:
    from mag7.analytics.dcf import (
        DcfAssumptions,
        DcfInputs,
        implied_terminal_growth,
    )

    inputs = DcfInputs(revenue=100.0, tax_rate=0.0, net_cash=0.0, shares=1.0)
    assumptions = DcfAssumptions(
        growth=(0.10,), margins=(1.0,), wacc=0.10, terminal_growth=0.02
    )
    assert implied_terminal_growth(
        _one_year_dcf_target(0.10, 0.02), inputs, assumptions
    ) == pytest.approx(2.0, rel=1e-6, abs=1e-6)


def test_implied_wacc_matches_an_independent_worked_example() -> None:
    from mag7.analytics.dcf import DcfAssumptions, DcfInputs, implied_wacc

    inputs = DcfInputs(revenue=100.0, tax_rate=0.0, net_cash=0.0, shares=1.0)
    assumptions = DcfAssumptions(
        growth=(0.10,), margins=(1.0,), wacc=0.10, terminal_growth=0.02
    )
    assert implied_wacc(
        _one_year_dcf_target(0.10, 0.02), inputs, assumptions
    ) == pytest.approx(10.0, rel=1e-6, abs=1e-6)


def test_dcf_assumptions_reject_mismatched_vectors() -> None:
    from mag7.analytics.dcf import DcfAssumptions

    with pytest.raises(ValueError):
        DcfAssumptions(
            growth=(0.10,), margins=(0.20, 0.20), wacc=0.10, terminal_growth=0.02
        )


def test_dcf_scenarios_match_the_published_assumptions() -> None:
    from mag7.analytics.dcf import DCF_SCENARIOS

    assert DCF_SCENARIOS["Base"].wacc == pytest.approx(0.138, rel=1e-9)
    assert DCF_SCENARIOS["Base"].terminal_growth == pytest.approx(0.03, rel=1e-9)
    assert DCF_SCENARIOS["Bear"].wacc == pytest.approx(0.145, rel=1e-9)
    assert DCF_SCENARIOS["Bull"].wacc == pytest.approx(0.125, rel=1e-9)
    assert DCF_SCENARIOS["Bear"].terminal_growth == pytest.approx(0.025, rel=1e-9)
    assert DCF_SCENARIOS["Bull"].terminal_growth == pytest.approx(0.035, rel=1e-9)
    assert DCF_SCENARIOS["Base"].growth == (
        0.18, 0.15, 0.12, 0.10, 0.08, 0.06, 0.05, 0.04, 0.035, 0.03
    )
    assert DCF_SCENARIOS["Base"].margins == (
        0.58, 0.56, 0.55, 0.54, 0.53, 0.52, 0.51, 0.50, 0.50, 0.50
    )
    assert DCF_SCENARIOS["Bear"].growth == (
        0.15, 0.10, 0.08, 0.06, 0.04, 0.03, 0.025, 0.02, 0.02, 0.02
    )
    assert DCF_SCENARIOS["Bull"].margins == (
        0.60, 0.59, 0.58, 0.57, 0.56, 0.55, 0.54, 0.53, 0.52, 0.52
    )


def _nvda_inputs():
    import csv
    import json
    from pathlib import Path

    from mag7.analytics.altman import AltmanInputs
    from mag7.analytics.dcf import DcfInputs
    from mag7.analytics.eva import EvaInputs

    data = json.loads(Path("data/nvda_fy.json").read_text(encoding="utf-8"))
    income = data["income"]
    balance = data["balance"]
    meta = data["meta"]
    total_debt = [
        a + b for a, b in zip(balance["debt_current"], balance["debt_noncurrent"])
    ]
    cash_and_securities = [
        a + b
        for a, b in zip(balance["cash"], balance["marketable_securities_current"])
    ]
    eva = EvaInputs(
        ebit=income["operating_income"],
        equity=balance["equity"],
        total_debt=total_debt,
        cash_and_securities=cash_and_securities,
        market_value=meta["market_cap"],
        interest_expense=income["interest_expense"],
        average_debt=meta["debt_average"],
        cost_of_equity=0.045 + 1.7 * 0.055,
        tax_rate=meta["tax_rate_statutory"],
    )
    altman = AltmanInputs(
        total_assets=balance["total_assets"][-1],
        total_liabilities=balance["total_liabilities"][-1],
        current_assets=balance["current_assets"][-1],
        current_liabilities=balance["current_liabilities"][-1],
        retained_earnings=balance["retained_earnings"][-1],
        ebit=income["operating_income"][-1],
        revenue=income["revenue"][-1],
    )
    dcf = DcfInputs(
        revenue=income["revenue"][-1],
        tax_rate=meta["tax_rate_statutory"],
        net_cash=cash_and_securities[-1] - total_debt[-1],
        shares=meta["shares_diluted"][-1],
    )
    with Path("data/nvda_price.csv").open(newline="", encoding="utf-8") as handle:
        price = float(next(csv.DictReader(handle))["price"])
    return eva, altman, dcf, price


def test_nvda_models_match_published_dashboard_values() -> None:
    from mag7.analytics.altman import altman_z
    from mag7.analytics.dcf import (
        DCF_SCENARIOS,
        dcf_per_share,
        implied_terminal_growth,
        implied_wacc,
    )
    from mag7.analytics.eva import build_eva

    eva_inputs, altman_inputs, dcf_inputs, price = _nvda_inputs()

    eva = build_eva(eva_inputs)
    assert eva.eva[-1] == pytest.approx(88_736_764_147.91449, rel=1e-9)
    assert eva.wacc[-1] == pytest.approx(13.82584744158279, rel=1e-9)
    assert eva.roic_net_capital[-1] == pytest.approx(99.80691826946368, rel=1e-9)
    assert eva.spread[-1] == pytest.approx(85.98107082788088, rel=1e-9)

    assert altman_z(altman_inputs, eva_inputs.equity[-1]) == pytest.approx(
        6.568158595024654, rel=1e-9
    )
    assert altman_z(altman_inputs, eva_inputs.market_value[-1]) == pytest.approx(
        53.13701741142538, rel=1e-9
    )

    assert dcf_per_share(dcf_inputs, DCF_SCENARIOS["Bear"]) == pytest.approx(
        35.25751714105998, rel=1e-9
    )
    assert dcf_per_share(dcf_inputs, DCF_SCENARIOS["Base"]) == pytest.approx(
        52.21669478153773, rel=1e-9
    )
    assert dcf_per_share(dcf_inputs, DCF_SCENARIOS["Bull"]) == pytest.approx(
        76.18304078398765, rel=1e-9
    )

    base = DCF_SCENARIOS["Base"]
    assert implied_terminal_growth(price, dcf_inputs, base) == pytest.approx(
        11.538297301758913, rel=1e-9
    )
    assert implied_wacc(price, dcf_inputs, base) == pytest.approx(
        7.244107392289584, rel=1e-9
    )


def test_nvda_renderer_uses_the_extracted_models(monkeypatch, tmp_path) -> None:
    from mag7.render import nvda as nvda_render

    calls: list[str] = []
    for name in ("build_eva", "altman_z", "dcf_per_share"):
        original = getattr(nvda_render, name)

        def make_spy(label: str, function):
            def spy(*args, **kwargs):
                calls.append(label)
                return function(*args, **kwargs)

            return spy

        monkeypatch.setattr(nvda_render, name, make_spy(name, original))

    nvda_render.render(out_path=tmp_path / "nvda.html")
    assert {"build_eva", "altman_z", "dcf_per_share"} <= set(calls)
