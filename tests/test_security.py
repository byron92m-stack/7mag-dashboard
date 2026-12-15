"""Security regression tests for untrusted report/price metadata."""

from __future__ import annotations

import csv
import json

import pytest

from mag7 import paths
from mag7.analytics.metrics import fmt_b
from mag7.config import get_company
from mag7.render.company import build_dashboard as build_company_dashboard
from mag7.render.nvda import _json_for_script
from mag7.render.nvda import build_dashboard as build_nvda_dashboard


PAYLOAD = '</script><img src=x onerror=alert(1)><b>pwn</b>'


def _load(ticker: str, kind: str) -> dict:
    path = paths.annual_path(ticker) if kind == "annual" else paths.quarters_path(ticker)
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_escaped(html: str) -> None:
    assert PAYLOAD not in html
    assert "<img src=x" not in html
    assert "&lt;img src=x" in html


def test_generic_dashboard_escapes_price_and_filing_metadata() -> None:
    annual = _load("AAPL", "annual")
    quarters = _load("AAPL", "quarters")
    quarters["latest_10q"]["label"] = PAYLOAD
    quarters["latest_10q"]["filed"] = PAYLOAD
    quarters["latest_10q"]["accn"] = PAYLOAD
    quarters["meta"]["note_q4_weeks"] = PAYLOAD
    quarters["periods"][-1]["label"] = PAYLOAD
    quarters["ytd"]["label"] = PAYLOAD
    price = {"price": 100.0, "as_of": PAYLOAD, "source": PAYLOAD}

    html = build_company_dashboard(
        annual, quarters, price, get_company("AAPL")
    )
    _assert_escaped(html)


def test_nvda_dashboard_escapes_price_and_filing_metadata(tmp_path) -> None:
    annual = _load("NVDA", "annual")
    quarters = _load("NVDA", "quarters")
    quarters["latest_10q"]["filed"] = PAYLOAD
    quarters["latest_10q"]["accn"] = PAYLOAD
    quarters["meta"]["note_q4_weeks"] = PAYLOAD
    price_path = tmp_path / "nvda_price.csv"
    with price_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["price", "as_of", "source"])
        writer.writeheader()
        writer.writerow({"price": 100.0, "as_of": PAYLOAD, "source": PAYLOAD})

    html = build_nvda_dashboard(annual, quarters, price_path)
    _assert_escaped(html)
    assert "<td>Shares as of</td>" in html


def test_plotly_json_helper_blocks_script_breakout() -> None:
    serialized = _json_for_script({"label": PAYLOAD, "value": 1.0})
    assert "</script>" not in serialized
    assert "<img" not in serialized
    assert "\\u003c/script\\u003e" in serialized


def test_comparison_table_escapes_cells() -> None:
    from mag7.render.compare import _table

    html = _table(["Header", PAYLOAD], [[PAYLOAD, fmt_b(1)]], "table-test")
    assert PAYLOAD not in html
    assert "&lt;img src=x" in html


def test_parse_xml_accepts_normal_documents() -> None:
    from mag7.sec.xml import parse_xml

    root = parse_xml(b"<root><item>1</item></root>")
    assert root.tag == "root"


def test_parse_xml_rejects_dtd_and_entities() -> None:
    from mag7.sec.xml import parse_xml

    with pytest.raises(ValueError):
        parse_xml(b'<!DOCTYPE root [<!ENTITY x "boom">]><root>&x;</root>')
    with pytest.raises(ValueError):
        parse_xml(b"<!ENTITY x 'boom'><root/>")


def test_parse_xml_rejects_oversized_documents() -> None:
    from mag7.sec.xml import parse_xml

    with pytest.raises(ValueError):
        parse_xml(b"<root/>", max_bytes=3)


def test_sec_cache_paths_are_sanitized() -> None:
    from mag7.sec.client import _safe_accession, _safe_filename, _safe_label

    assert _safe_accession("0001045810-26-000101") == "000104581026000101"
    with pytest.raises(ValueError):
        _safe_accession("../../etc/passwd")
    assert "/" not in _safe_label("../../10q")
    assert "/" not in _safe_filename("../../instance.xml")
    assert _safe_filename("../../instance.xml").endswith("instance.xml")


def test_market_estimates_escape_third_party_source() -> None:
    annual = _load("AAPL", "annual")
    quarters = _load("AAPL", "quarters")
    price = {"price": 100.0, "as_of": "2026-12-10", "source": "test"}
    market = {
        "price_as_of": "2026-12-10",
        "forward": {"fy": "FY2027E", "eps": 1.0, "source": PAYLOAD},
        "forward_pe": 10.0,
        "pe_median_5y": 20.0,
        "pe_median_years_used": 5,
        "pe_history": [{}, {}, {}, {}, {}],
        "ytd": {"return_pct": 1.0},
        "history_source": PAYLOAD,
    }
    html = build_company_dashboard(
        annual, quarters, price, get_company("AAPL"), market=market
    )
    _assert_escaped(html)
