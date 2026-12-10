"""Load and validate the company registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from mag7 import paths


@dataclass(frozen=True)
class Company:
    ticker: str
    name: str
    cik: str
    fiscal_year_end_month: int
    currency: str = "USD"
    sector: str = ""
    beta: float | None = None
    risk_free: float | None = None
    equity_risk_premium: float | None = None
    tax_rate: float = 0.21
    implemented: bool = False
    colors: dict[str, str] = field(default_factory=dict)
    annual_segments: dict[str, Any] = field(default_factory=dict)
    quarterly: dict[str, Any] = field(default_factory=dict)
    balance_rows: list[dict[str, str]] = field(default_factory=list)

    @property
    def cik_int(self) -> int:
        return int(self.cik)

    @property
    def cik_padded(self) -> str:
        return self.cik.zfill(10)


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(f"Missing company registry: {path}")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_companies(path: Path | None = None) -> dict[str, Company]:
    payload = _load_yaml(path or paths.CONFIG_PATH)
    defaults = payload.get("defaults", {})
    companies: dict[str, Company] = {}
    for ticker, raw in (payload.get("companies") or {}).items():
        data = {**defaults, **raw}
        companies[ticker.upper()] = Company(
            ticker=ticker.upper(),
            name=data.get("name", ticker.upper()),
            cik=str(data["cik"]).zfill(10),
            fiscal_year_end_month=int(data["fiscal_year_end_month"]),
            currency=data.get("currency", "USD"),
            sector=data.get("sector", ""),
            beta=data.get("beta"),
            risk_free=data.get("risk_free"),
            equity_risk_premium=data.get("equity_risk_premium"),
            tax_rate=float(data.get("tax_rate", 0.21)),
            implemented=bool(data.get("implemented", False)),
            colors=data.get("colors") or {},
            annual_segments=data.get("annual_segments") or {},
            quarterly=data.get("quarterly") or {},
            balance_rows=data.get("balance_rows") or [],
        )
    return companies


def get_company(ticker: str, path: Path | None = None) -> Company:
    companies = load_companies(path)
    key = ticker.upper()
    if key not in companies:
        raise SystemExit(
            f"Unknown company {ticker!r}. Available: {', '.join(sorted(companies))}"
        )
    return companies[key]
