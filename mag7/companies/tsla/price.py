#!/usr/bin/env python3
"""Compatibility wrapper: refresh the TSLA market price."""

from __future__ import annotations

from mag7.companies.price import fetch_price


def main() -> int:
    return fetch_price("TSLA")


if __name__ == "__main__":
    raise SystemExit(main())
