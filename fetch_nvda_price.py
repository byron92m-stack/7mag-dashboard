#!/usr/bin/env python3
"""Compatibility wrapper: refresh the NVDA market price.

Prefer:
    python -m mag7 price NVDA

This wrapper keeps the historical command working:
    python fetch_nvda_price.py
"""

from mag7.companies.nvda.price import main

if __name__ == "__main__":
    raise SystemExit(main())
