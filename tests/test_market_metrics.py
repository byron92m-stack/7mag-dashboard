"""Unit tests for the third-party market metrics."""

from __future__ import annotations

import pytest


def test_forward_pe_matches_a_worked_example() -> None:
    from mag7.analytics.market_metrics import forward_pe

    assert forward_pe(100.0, 5.0) == pytest.approx(20.0, rel=1e-9, abs=1e-6)
    assert forward_pe(100.0, -2.0) is None
    assert forward_pe(100.0, 0.0) is None
    assert forward_pe(None, 5.0) is None
    assert forward_pe(100.0, None) is None


def test_pe_median_excludes_non_positive_and_missing_years() -> None:
    from mag7.analytics.market_metrics import PePoint, pe_median

    points = [
        PePoint("FY1", "2021-12-31", "2021-12-31", 120.0, 10.0, 12.0),
        PePoint("FY2", "2022-12-31", "2022-12-30", 84.0, -0.27, None),
        PePoint("FY3", "2023-12-31", "2023-12-29", 151.94, 2.9, 52.39),
        PePoint("FY4", "2024-12-31", "2024-12-31", 219.39, 5.53, 39.67),
        PePoint("FY5", "2025-12-31", "2025-12-31", 230.82, 7.17, 32.19),
    ]
    median, years = pe_median(points)
    assert median == pytest.approx(35.93, rel=1e-9, abs=1e-6)
    assert years == 4


def test_pe_median_handles_empty_history() -> None:
    from mag7.analytics.market_metrics import pe_median

    assert pe_median([]) == (None, 0)


def test_ytd_return_matches_a_worked_example() -> None:
    from mag7.analytics.market_metrics import ytd_return

    assert ytd_return(110.0, 100.0) == pytest.approx(10.0, rel=1e-9, abs=1e-6)
    assert ytd_return(100.0, 0.0) is None
    assert ytd_return(None, 100.0) is None
    assert ytd_return(100.0, None) is None


def test_build_market_payload_matches_a_worked_example() -> None:
    from mag7.companies.market import build_market_payload

    annual = {
        "fiscal_years": ["FY1", "FY2"],
        "fiscal_year_ends": ["2024-12-31", "2025-12-31"],
        "income": {"eps_diluted": [1.0, 2.0]},
    }
    price_row = {"price": "100", "as_of": "2026-12-10", "source": "test"}
    forecast_rows = [
        {"fiscalEnd": "Dec 2026", "consensusEPSForecast": 4.0, "noOfEstimates": 3},
        {"fiscalEnd": "Dec 2027", "consensusEPSForecast": 5.0, "noOfEstimates": 3},
    ]
    history = [
        ("2024-12-31", 20.0),
        ("2025-12-31", 40.0),
        ("2026-12-10", 100.0),
    ]
    payload = build_market_payload(
        "TEST", annual, price_row, forecast_rows, history, "2026-12-15"
    )
    assert payload["forward"]["fy"] == "FY2026E"
    assert payload["forward"]["eps"] == pytest.approx(4.0)
    assert payload["forward_pe"] == pytest.approx(25.0)
    assert [row["pe"] for row in payload["pe_history"]] == [
        pytest.approx(20.0),
        pytest.approx(20.0),
    ]
    assert payload["pe_median_5y"] == pytest.approx(20.0)
    assert payload["pe_median_years_used"] == 2
    assert payload["ytd"]["return_pct"] == pytest.approx(150.0)


@pytest.mark.parametrize(
    "ticker, forward_pe, median_pe, median_years, ytd",
    [
        ("NVDA", 13.8448, 51.2866, 5, -28.7346),
        ("AAPL", 37.0783, 34.2440, 5, 28.8862),
        ("MSFT", 23.0779, 35.1798, 5, -4.9915),
        ("GOOGL", 13.8144, 24.0845, 5, -12.9649),
        ("AMZN", 32.0526, 45.5643, 4, 8.1752),
        ("META", 22.2440, 24.4263, 5, -2.3754),
        ("TSLA", 534.3846, 197.9608, 5, -22.7631),
    ],
)
def test_market_snapshot_matches_known_values(
    ticker: str,
    forward_pe: float,
    median_pe: float,
    median_years: int,
    ytd: float,
) -> None:
    import json

    from mag7 import paths

    payload = json.loads(paths.market_path(ticker).read_text(encoding="utf-8"))
    assert payload["forward_pe"] == pytest.approx(forward_pe, rel=1e-9, abs=1e-6)
    assert payload["pe_median_5y"] == pytest.approx(median_pe, rel=1e-9, abs=1e-6)
    assert payload["pe_median_years_used"] == median_years
    assert payload["ytd"]["return_pct"] == pytest.approx(ytd, rel=1e-9, abs=1e-6)
