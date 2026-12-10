#!/usr/bin/env python3
"""Compatibility wrapper: fetch and normalize NVIDIA annual data.

Prefer:
    python -m mag7.cli fetch NVDA --annual-only

This wrapper keeps the historical command working:
    python fetch_sec_nvda.py --refresh
"""

from mag7.companies.nvda.annual import main

if __name__ == "__main__":
    raise SystemExit(main())
