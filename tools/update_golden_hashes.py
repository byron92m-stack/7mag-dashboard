#!/usr/bin/env python3
"""Update the SHA256 manifest for generated dashboards.

Run ``make build`` first, then ``make hashes``. The manifest lets CI verify
generated HTML without committing multi-megabyte artifacts.
"""

from __future__ import annotations

import argparse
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args(argv)
    current = {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in TARGETS
    }
    if args.check:
        expected = json.loads(OUT.read_text(encoding="utf-8"))
        mismatches = [
            name for name in TARGETS if current[name] != expected.get(name)
        ]
        if mismatches:
            print("Mismatched generated HTML:")
            for name in mismatches:
                print(f"  {name}")
            print("Run `make hashes` after an intentional dashboard change.")
            return 1
        print(f"OK: {len(TARGETS)} generated dashboards match {OUT}")
        return 0
    OUT.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
