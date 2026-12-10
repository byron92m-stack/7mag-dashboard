#!/usr/bin/env python3
"""Compatibility wrapper: refresh the AAPL market price."""

from __future__ import annotations

from mag7.companies.price import fetch_price


def main() -> int:
    return fetch_price("AAPL")


if __name__ == "__main__":
    raise SystemExit(main())
