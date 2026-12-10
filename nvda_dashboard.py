#!/usr/bin/env python3
"""Compatibility wrapper: render the NVIDIA dashboard.

Prefer:
    python -m mag7.cli build NVDA

This wrapper keeps the historical command working:
    python nvda_dashboard.py
"""

from mag7.render.nvda import main

if __name__ == "__main__":
    raise SystemExit(main())
