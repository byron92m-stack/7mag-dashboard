#!/usr/bin/env python3
"""Compatibility wrapper: fetch and normalize NVIDIA quarterly data.

Prefer:
    python -m mag7.cli fetch NVDA --quarters-only

This wrapper keeps the historical command working:
    python fetch_sec_nvda_quarters.py --refresh
"""

from mag7.companies.nvda.quarterly import main

if __name__ == "__main__":
    raise SystemExit(main())
