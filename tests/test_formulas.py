"""Formula and edge-case tests for TTM, Q4, multiples and fact selection."""

from __future__ import annotations

import pytest

from mag7.analytics.company_metrics import ttm_from_reports
from mag7.analytics.metrics import cagr, pct, safe_div, yoy
from mag7.companies.msft.quarterly import build_cashflow_sequence
from mag7.sec.tags import annual_entries, build_series, pick


def test_ttm_uses_current_and_prior_ytd() -> None:
    fy = {"fiscal_year_ends": ["2025-12-31"], "income": {"revenue": [100.0]}}
    q = {
        "latest_10q": {"end": "2026-03-31"},
        "ytd_income": {"revenue": 30.0},
        "prior_year": {"ytd_income": {"revenue": 20.0}},
    }
    assert ttm_from_reports(fy, q, "income", "revenue").value == 110.0


def test_ttm_falls_back_to_annual_when_10k_is_newer() -> None:
    fy = {"fiscal_year_ends": ["2026-09-30"], "income": {"revenue": [100.0]}}
    q = {
        "latest_10q": {"end": "2026-06-30"},
        "ytd_income": {"revenue": 70.0},
        "prior_year": {"ytd_income": {"revenue": 60.0}},
    }
    assert ttm_from_reports(fy, q, "income", "revenue").value == 100.0


def test_ttm_falls_back_to_annual_when_prior_ytd_is_missing() -> None:
    fy = {"fiscal_year_ends": ["2025-12-31"], "income": {"revenue": [100.0]}}
    q = {"latest_10q": {"end": "2026-03-31"}, "ytd_income": {"revenue": 30.0}}
    assert ttm_from_reports(fy, q, "income", "revenue").value == 100.0


def _msft_facts() -> dict:
    quarters = {
        "2025-09-30": ("2025-07-01", 30.0, 10.0),
        "2025-12-31": ("2025-07-01", 60.0, 20.0),
        "2026-03-31": ("2025-07-01", 90.0, 30.0),
        "2026-09-30": ("2026-07-01", 40.0, 5.0),
    }
    cfo = []
    capex = []
    for end, (start, cfo_value, capex_value) in quarters.items():
        cfo.append({"start": start, "end": end, "val": cfo_value})
        capex.append({"start": start, "end": end, "val": capex_value})
    cfo.append({"start": "2025-07-01", "end": "2026-06-30", "val": 120.0})
    capex.append({"start": "2025-07-01", "end": "2026-06-30", "val": 40.0})
    return {
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": cfo}},
        "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": capex}},
    }


def test_q4_is_derived_from_annual_minus_nine_months() -> None:
    facts = _msft_facts()
    sequence = build_cashflow_sequence(
        facts,
        ["2025-09-30", "2025-12-31", "2026-03-31", "2026-09-30"],
        "2026-06-30",
    )
    assert sequence["cfo"] == [30.0, 30.0, 30.0, 40.0]
    assert sequence["capex"] == [10.0, 10.0, 10.0, 5.0]
    assert sequence["fcf"] == [20.0, 20.0, 20.0, 35.0]


def test_negative_equity_and_negative_multiples_are_finite() -> None:
    assert pct(10.0, -100.0) == -10.0
    assert pct(10.0, 0.0) is None
    assert safe_div(100.0, -10.0) == -10.0
    assert safe_div(100.0, 0.0) is None
    assert yoy([100.0, None, 50.0]) == [None, None, None]
    assert cagr([-100.0, 50.0]) is None


def test_restatement_picks_the_latest_filed_fact() -> None:
    entries = [
        {
            "end": "2025-12-31",
            "start": None,
            "filed": "2026-02-01",
            "accn": "a",
            "val": 100.0,
        },
        {
            "end": "2025-12-31",
            "start": None,
            "filed": "2026-06-01",
            "accn": "b",
            "val": 120.0,
        },
    ]
    assert pick(entries, "2025-12-31", False) == 120.0


def test_missing_tags_return_none_instead_of_crashing() -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": []}}}
    assert build_series(facts, ["MissingTag"], ["2025-12-31"], True) == [None]
    assert annual_entries(facts, "MissingTag") == []


def test_annual_entries_ignore_10q_and_partial_years() -> None:
    facts = {
        "Assets": {
            "units": {
                "USD": [
                    {
                        "form": "10-K",
                        "fp": "FY",
                        "end": "2025-12-31",
                        "val": 100.0,
                    },
                    {
                        "form": "10-Q",
                        "fp": "Q3",
                        "end": "2026-09-30",
                        "val": 90.0,
                    },
                ]
            }
        }
    }
    assert len(annual_entries(facts, "Assets")) == 1
    assert annual_entries(facts, "Assets")[0]["val"] == 100.0
