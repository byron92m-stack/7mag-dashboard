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


def dashboard_path(ticker: str) -> Path:
    """Default self-contained HTML output."""
    if ticker.upper() == "NVDA":
        # Keep the published GitHub Pages entry point stable.
        return ROOT / "nvda_dashboard.html"
    return BUILD_DIR / f"{ticker.lower()}_dashboard.html"
