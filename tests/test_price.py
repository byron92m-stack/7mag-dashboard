"""Tests for the shared Nasdaq price fetcher."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from mag7.companies import price as price_module


class _Response:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()


def test_parse_helpers() -> None:
    assert price_module.parse_price("$1,234.50") == 1234.5
    assert price_module.parse_date("Dec 10, 2026 4:00 PM") == "2026-12-10"


def test_fetch_price_writes_expected_csv(tmp_path: Path, monkeypatch) -> None:
    output = tmp_path / "msft_price.csv"
    monkeypatch.setattr(price_module.paths, "price_path", lambda ticker: output)
    payload = {
        "data": {
            "secondaryData": {
                "lastSalePrice": "$459.48",
                "lastTradeTimestamp": "Dec 10, 2026 4:00 PM",
            }
        }
    }
    monkeypatch.setattr(
        price_module.urllib.request,
        "urlopen",
        lambda request, timeout=30: _Response(payload),
    )

    assert price_module.fetch_price("MSFT") == 0
    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [
        {"price": "459.48", "as_of": "2026-12-10", "source": "Nasdaq close"}
    ]
