#!/usr/bin/env python3
"""Update the SHA256 manifest for generated dashboards.

Run ``make build`` first, then ``make hashes``. The manifest lets CI verify
generated HTML without committing multi-megabyte artifacts.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "golden_html.json"
TARGETS = [
    "nvda_dashboard.html",
    "aapl_dashboard.html",
    "msft_dashboard.html",
    "googl_dashboard.html",
    "amzn_dashboard.html",
    "meta_dashboard.html",
    "tsla_dashboard.html",
    "mag7_comparison.html",
]


def main() -> int:
    manifest = {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in TARGETS
    }
    OUT.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
