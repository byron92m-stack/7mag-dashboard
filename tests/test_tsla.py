"""Golden tests for the Tesla tenant."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mag7 import paths
from mag7.companies.tsla import annual, quarterly
from mag7.render.company import render


def _without_timestamp(payload: dict) -> dict:
    payload = json.loads(json.dumps(payload))
    payload.pop("generated_at", None)
    return payload


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.raw
def test_tsla_annual_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("TSLA")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw TSLA caches missing; run: python -m mag7 fetch TSLA --refresh")
    output = tmp_path / "tsla_fy.json"
    assert annual.main(["--offline", "--output", str(output)]) == 0
    expected = json.loads(paths.annual_path("TSLA").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


@pytest.mark.raw
def test_tsla_quarters_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("TSLA")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw TSLA caches missing; run: python -m mag7 fetch TSLA --refresh")
    output = tmp_path / "tsla_quarters.json"
    assert quarterly.main(["--offline", "--output", str(output)]) == 0
    expected = json.loads(paths.quarters_path("TSLA").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


def test_tsla_validation_passes() -> None:
    for path in (paths.annual_path("TSLA"), paths.quarters_path("TSLA")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["validation"]["ok"] is True


def test_tsla_dashboard_builds(tmp_path: Path) -> None:
    output = tmp_path / "tsla.html"
    render("TSLA", out_path=output)
    html = output.read_text(encoding="utf-8")
    assert "Tesla, Inc." in html
    assert "Q3 FY2026" in html
    assert "Energy Generation &amp; Storage" in html
    assert _sha256(output) == _sha256(paths.dashboard_path("TSLA"))
