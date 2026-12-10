"""Golden tests for the Microsoft tenant and the derived Q4."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mag7 import paths
from mag7.companies.msft import annual, quarterly
from mag7.render.company import render


def _without_timestamp(payload: dict) -> dict:
    payload = json.loads(json.dumps(payload))
    payload.pop("generated_at", None)
    return payload


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.raw
def test_msft_annual_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("MSFT")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw MSFT caches missing; run: python -m mag7 fetch MSFT --refresh")
    output = tmp_path / "msft_fy.json"
    assert annual.main(["--offline", "--output", str(output)]) == 0
    expected = json.loads(paths.annual_path("MSFT").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


@pytest.mark.raw
def test_msft_quarters_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("MSFT")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw MSFT caches missing; run: python -m mag7 fetch MSFT --refresh")
    output = tmp_path / "msft_quarters.json"
    assert quarterly.main(["--offline", "--output", str(output)]) == 0
    expected = json.loads(paths.quarters_path("MSFT").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


def test_msft_validation_and_q4() -> None:
    fy = json.loads(paths.annual_path("MSFT").read_text(encoding="utf-8"))
    q = json.loads(paths.quarters_path("MSFT").read_text(encoding="utf-8"))
    assert fy["validation"]["ok"] is True
    assert q["validation"]["ok"] is True
    labels = [period["label"] for period in q["periods"]]
    assert labels == ["Q2 FY2026", "Q3 FY2026", "Q4 FY2026", "Q1 FY2027"]
    assert q["periods"][2]["derived"] is True
    # Q1 FY2026 (prior) + Q2 + Q3 + Q4 must equal the FY2026 10-K revenue.
    fy2026_sum = (
        q["prior_year"]["income"]["revenue"]
        + q["income"]["revenue"][0]
        + q["income"]["revenue"][1]
        + q["income"]["revenue"][2]
    )
    assert abs(fy2026_sum - fy["income"]["revenue"][-1]) < 5e6


def test_msft_dashboard_builds(tmp_path: Path) -> None:
    output = tmp_path / "msft.html"
    render("MSFT", out_path=output)
    html = output.read_text(encoding="utf-8")
    assert "Microsoft Corporation" in html
    assert "Q1 FY2027" in html
    assert "Agents &amp; Infrastructure" in html
    assert _sha256(output) == _sha256(paths.dashboard_path("MSFT"))
