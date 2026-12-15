"""Canonical paths for the Mag7 project."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "companies.yaml"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
BUILD_DIR = ROOT / "dist"


def raw_dir(ticker: str) -> Path:
    """Cached SEC downloads for one company (gitignored)."""
    return RAW_DIR / ticker.upper()


def annual_path(ticker: str) -> Path:
    """Normalized annual dataset (committed)."""
    return DATA_DIR / f"{ticker.lower()}_fy.json"


def quarters_path(ticker: str) -> Path:
    """Normalized quarterly dataset (committed when available)."""
    return DATA_DIR / f"{ticker.lower()}_quarters.json"


def price_path(ticker: str) -> Path:
    """Committed price snapshot used by the valuation."""
    return DATA_DIR / f"{ticker.lower()}_price.csv"


def market_path(ticker: str) -> Path:
    """Committed third-party market estimates and historical prices."""
    return DATA_DIR / f"{ticker.lower()}_market.json"


def dashboard_path(ticker: str) -> Path:
    """Default self-contained HTML output, published at the repository root."""
    return ROOT / f"{ticker.lower()}_dashboard.html"


def comparison_data_path() -> Path:
    return DATA_DIR / "mag7_comparison.json"


def comparison_dashboard_path() -> Path:
    return ROOT / "mag7_comparison.html"
