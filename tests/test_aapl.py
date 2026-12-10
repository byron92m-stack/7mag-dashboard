"""Golden tests for the Apple tenant."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mag7 import paths
from mag7.companies.aapl import annual, quarterly
from mag7.render.company import render


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _without_timestamp(payload: dict) -> dict:
    payload = json.loads(json.dumps(payload))
    payload.pop("generated_at", None)
    return payload


@pytest.mark.raw
def test_aapl_annual_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("AAPL")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw AAPL caches missing; run: python -m mag7 fetch AAPL --refresh")
    output = tmp_path / "aapl_fy.json"
    assert annual.main(["--offline", "--output", str(output)]) == 0
    expected = json.loads(paths.annual_path("AAPL").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


@pytest.mark.raw
def test_aapl_quarters_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("AAPL")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw AAPL caches missing; run: python -m mag7 fetch AAPL --refresh")
    output = tmp_path / "aapl_quarters.json"
    assert quarterly.main(["--offline", "--output", str(output)]) == 0
    expected = json.loads(paths.quarters_path("AAPL").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


def test_aapl_validation_passes() -> None:
    for path in (paths.annual_path("AAPL"), paths.quarters_path("AAPL")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["validation"]["ok"] is True


def test_aapl_dashboard_builds(tmp_path: Path) -> None:
    output = tmp_path / "aapl.html"
    render("AAPL", out_path=output)
    html = output.read_text(encoding="utf-8")
    assert "Apple Inc." in html
    assert 'id="chart1"' in html
    assert 'id="chart6"' in html
    assert "Q3 FY2026" in html


def test_aapl_html_is_byte_identical(tmp_path: Path) -> None:
    output = tmp_path / "aapl.html"
    render("AAPL", out_path=output)
    assert _sha256(output) == _sha256(paths.dashboard_path("AAPL"))
