"""Golden tests for the Phase 2 refactor.

The normalized JSON and the self-contained HTML must remain identical to the
Phase 1 artefacts. Raw SEC caches are gitignored, so the normalization tests
skip when they are not present; run ``python -m mag7 fetch NVDA`` first.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mag7 import paths
from mag7.config import get_company, load_companies
from mag7.companies.nvda import annual, quarterly
from mag7.render.nvda import render


def _without_timestamp(payload: dict) -> dict:
    payload = json.loads(json.dumps(payload))
    payload.pop("generated_at", None)
    return payload


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_registry_has_the_seven_mag7_companies() -> None:
    companies = load_companies()
    assert set(companies) == {"AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"}
    nvda = get_company("NVDA")
    assert nvda.cik == "0001045810"
    assert nvda.fiscal_year_end_month == 1
    assert nvda.implemented is True
    assert companies["AAPL"].implemented is True
    assert companies["MSFT"].implemented is True
    assert companies["GOOGL"].implemented is True
    assert companies["AMZN"].implemented is True
    assert companies["META"].implemented is True
    assert companies["TSLA"].implemented is True
    assert all(company.implemented for company in companies.values())


@pytest.mark.raw
def test_nvda_annual_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("NVDA")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw NVDA caches missing; run: python -m mag7 fetch NVDA --refresh")

    output = tmp_path / "annual.json"
    assert annual.main(["--offline", "--output", str(output)]) == 0

    expected = json.loads(paths.annual_path("NVDA").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


@pytest.mark.raw
def test_nvda_quarters_golden(tmp_path: Path) -> None:
    raw = paths.raw_dir("NVDA")
    if not (raw / "companyfacts.json").exists():
        pytest.skip("raw NVDA caches missing; run: python -m mag7 fetch NVDA --refresh")

    output = tmp_path / "quarters.json"
    assert quarterly.main(["--offline", "--output", str(output)]) == 0

    expected = json.loads(paths.quarters_path("NVDA").read_text(encoding="utf-8"))
    actual = json.loads(output.read_text(encoding="utf-8"))
    assert _without_timestamp(actual) == _without_timestamp(expected)


def test_nvda_html_is_byte_identical(tmp_path: Path) -> None:
    output = tmp_path / "nvda.html"
    render(out_path=output)

    expected = paths.dashboard_path("NVDA")
    assert _sha256(output) == _sha256(expected)


def test_published_validation_passes() -> None:
    for path in (paths.annual_path("NVDA"), paths.quarters_path("NVDA")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["validation"]["ok"] is True
