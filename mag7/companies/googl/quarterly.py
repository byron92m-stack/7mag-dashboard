#!/usr/bin/env python3
"""Descarga y normaliza los trimestres recientes de NVIDIA (NVDA).

El adaptador es independiente del anual: no reescribe ``data/nvda_fy.json`` y
solo genera ``data/nvda_quarters.json`` con los últimos tres 10-Q y su
comparativo del año anterior.

Fuentes:
  - companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0001045810.json
  - submissions:  https://data.sec.gov/submissions/CIK0001045810.json
  - instancia XBRL del 10-Q más reciente (segmentos y mercado)

Uso:
  python -m mag7 fetch NVDA --quarters-only
  python -m mag7 fetch NVDA --quarters-only --refresh
  python -m mag7 fetch NVDA --quarters-only --offline

La SEC exige declarar el tráfico automatizado. Configura tu contacto real:
  export SEC_USER_AGENT="Tu Nombre tu@correo.com"
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

from mag7 import paths
from mag7.config import get_company
from mag7.normalize.periods import (
    compact_quarter_label,
    fiscal_year_label,
    latest_10qs,
    quarter_label,
)
from mag7.sec.client import SecClient

COMPANY = get_company("GOOGL")
CIK = COMPANY.cik
CIK_INT = COMPANY.cik_int
ROOT = paths.ROOT
DATA_DIR = paths.raw_dir("GOOGL")
OUT_PATH = paths.quarters_path("GOOGL")

COMPANYFACTS_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
SUBMISSIONS_URL = f"https://data.sec.gov/submissions/CIK{CIK}.json"
ARCHIVE_BASE = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}"
CLIENT = SecClient()

XBRL_NS = "{http://www.xbrl.org/2003/instance}"


def _segments(section: str) -> list[tuple[str, str]]:
    members = COMPANY.quarterly.get(section, {}).get("members", {})
    return [(label, member) for member, label in members.items()]


REPORTABLE_SEGMENTS = _segments("reportable_segments")
MARKET_PLATFORMS = _segments("market_platform")
GEOGRAPHIES = _segments("geography")
REPORTABLE_AXIS = COMPANY.quarterly.get("reportable_segments", {}).get(
    "axis", "StatementBusinessSegmentsAxis"
)
MARKET_AXIS = COMPANY.quarterly.get("market_platform", {}).get(
    "axis", "ProductOrServiceAxis"
)
GEO_AXIS = COMPANY.quarterly.get("geography", {}).get(
    "axis", "StatementGeographicalAxis"
)


def log(msg: str = "") -> None:
    print(msg, flush=True)


def http_get(url: str, cache: Path, refresh: bool = False) -> bytes:
    """Descarga con caché a través del cliente SEC compartido."""
    return CLIENT.get(url, cache, refresh)


def _days(start: str | None, end: str | None) -> int | None:
    if not start or not end:
        return None
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def pick(
    facts: dict,
    tags: list[str],
    end: str,
    duration: bool,
    unit: str = "USD",
    days: tuple[int, int] = (80, 100),
) -> tuple[float | None, str | None]:
    """Elige el hecho más reciente para un cierre y una duración dados."""
    for tag in tags:
        node = facts.get(tag, {}).get("units", {}).get(unit, [])
        candidates = [x for x in node if x.get("end") == end]
        if duration:
            candidates = [
                x
                for x in candidates
                if x.get("start") and days[0] <= (_days(x.get("start"), x.get("end")) or 0) <= days[1]
            ]
        else:
            candidates = [x for x in candidates if not x.get("start")]
        if candidates:
            chosen = max(
                candidates,
                key=lambda x: (x.get("filed", ""), x.get("accn", "")),
            )
            return chosen.get("val"), tag
    return None, None


def series(
    facts: dict,
    tags: list[str],
    ends: list[str],
    duration: bool,
    unit: str = "USD",
    days: tuple[int, int] = (80, 100),
) -> list[float | None]:
    return [pick(facts, tags, end, duration, unit, days)[0] for end in ends]


def derive(total, *parts):
    if total is None or any(p is None for p in parts):
        return None
    return total - sum(parts)


def build_income(facts: dict, ends: list[str], days=(80, 100)) -> dict:
    revenue = series(facts, ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"], ends, True, days=days)
    cogs = series(facts, ["CostOfRevenue", "CostOfGoodsAndServicesSold"], ends, True, days=days)
    gross = series(facts, ["GrossProfit"], ends, True, days=days)
    gross = [
        g if g is not None else (r - c if r is not None and c is not None else None)
        for g, r, c in zip(gross, revenue, cogs)
    ]
    rd = series(facts, ["ResearchAndDevelopmentExpense"], ends, True, days=days)
    sga_sales = series(facts, ["SellingAndMarketingExpense"], ends, True, days=days)
    sga_admin = series(
        facts, ["GeneralAndAdministrativeExpense"], ends, True, days=days
    )
    sga = [
        (a or 0) + (b or 0) if a is not None or b is not None else None
        for a, b in zip(sga_sales, sga_admin)
    ]
    opex = [
        (r or 0) + (s or 0) if r is not None or s is not None else None
        for r, s in zip(rd, sga)
    ]
    ebit = series(facts, ["OperatingIncomeLoss"], ends, True, days=days)
    nonop = series(facts, ["NonoperatingIncomeExpense"], ends, True, days=days)
    interest = series(
        facts,
        ["InterestExpenseNonoperating", "InterestExpense", "InterestExpenseDebt"],
        ends,
        True,
        days=days,
    )
    pretax = series(
        facts,
        [
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxes",
        ],
        ends,
        True,
        days=days,
    )
    tax = series(facts, ["IncomeTaxExpenseBenefit"], ends, True, days=days)
    net = series(facts, ["NetIncomeLoss"], ends, True, days=days)
    eps = series(facts, ["EarningsPerShareDiluted"], ends, True, "USD/shares", days)
    pretax = [
        p if p is not None else ((n + t) if n is not None and t is not None else None)
        for p, n, t in zip(pretax, net, tax)
    ]
    return {
        "revenue": revenue,
        "cost_of_revenue": cogs,
        "gross_profit": gross,
        "operating_expenses": opex,
        "research_development": rd,
        "selling_general_admin": sga,
        "operating_income": ebit,
        "nonoperating_income": nonop,
        "interest_expense": interest,
        "pretax_income": pretax,
        "income_tax": tax,
        "net_income": net,
        "eps_diluted": eps,
    }


def build_balance(facts: dict, ends: list[str]) -> dict:
    cash = series(facts, ["CashAndCashEquivalentsAtCarryingValue"], ends, False)
    marketable_current = series(
        facts, ["MarketableSecuritiesCurrent"], ends, False
    )
    ar = series(facts, ["AccountsReceivableNetCurrent"], ends, False)
    inventory = series(facts, ["InventoryNet"], ends, False)
    inventory = [v if v is not None else 0.0 for v in inventory]
    current_assets = series(facts, ["AssetsCurrent"], ends, False)
    other_current_assets = [
        derive(ca, c, mc, a, inv)
        for ca, c, mc, a, inv in zip(
            current_assets, cash, marketable_current, ar, inventory
        )
    ]
    non_marketable = series(
        facts,
        ["OtherLongTermInvestments", "EquitySecuritiesWithoutReadilyDeterminableFairValueAmount"],
        ends,
        False,
    )
    deferred_tax_assets = series(
        facts, ["DeferredIncomeTaxAssetsNet"], ends, False
    )
    ppe = series(
        facts,
        [
            "PropertyPlantAndEquipmentNet",
            "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
        ],
        ends,
        False,
    )
    operating_lease_assets = series(
        facts, ["OperatingLeaseRightOfUseAsset"], ends, False
    )
    goodwill = series(facts, ["Goodwill"], ends, False)
    goodwill = [v if v is not None else 0.0 for v in goodwill]
    intangibles = series(
        facts, ["IntangibleAssetsNetExcludingGoodwill"], ends, False
    )
    intangibles = [v if v is not None else 0.0 for v in intangibles]
    total_assets = series(facts, ["Assets"], ends, False)
    total_noncurrent = [
        (a - ca) if a is not None and ca is not None else None
        for a, ca in zip(total_assets, current_assets)
    ]
    other_noncurrent_assets = [
        derive(tn, nm, dta, p, ola, g, i)
        for tn, nm, dta, p, ola, g, i in zip(
            total_noncurrent,
            non_marketable,
            deferred_tax_assets,
            ppe,
            operating_lease_assets,
            goodwill,
            intangibles,
        )
    ]

    ap = series(facts, ["AccountsPayableCurrent"], ends, False)
    accrued_comp = series(
        facts, ["EmployeeRelatedLiabilitiesCurrent"], ends, False
    )
    accrued_liab = series(facts, ["AccruedLiabilitiesCurrent"], ends, False)
    deferred_rev = series(
        facts, ["ContractWithCustomerLiabilityCurrent"], ends, False
    )
    current_liabilities = series(facts, ["LiabilitiesCurrent"], ends, False)
    accrued_revenue_share = [
        derive(cl, a, ac, al, dr)
        for cl, a, ac, al, dr in zip(
            current_liabilities,
            ap,
            accrued_comp,
            accrued_liab,
            deferred_rev,
        )
    ]

    debt_noncurrent = series(
        facts, ["LongTermDebtNoncurrent", "LongTermDebt"], ends, False
    )
    debt_current = series(
        facts, ["LongTermDebtCurrent", "DebtCurrent"], ends, False
    )
    commercial_paper = series(facts, ["CommercialPaper"], ends, False)
    income_taxes_noncurrent = series(
        facts, ["AccruedIncomeTaxesNoncurrent"], ends, False
    )
    operating_lease_liabilities = series(
        facts, ["OperatingLeaseLiabilityNoncurrent"], ends, False
    )
    other_ncl = series(facts, ["OtherLiabilitiesNoncurrent"], ends, False)
    total_liabilities = series(facts, ["Liabilities"], ends, False)
    deferred_income_taxes = [
        derive(
            (tl - cl) if tl is not None and cl is not None else None,
            dn,
            itn,
            oll,
            oncl,
        )
        for tl, cl, dn, itn, oll, oncl in zip(
            total_liabilities,
            current_liabilities,
            debt_noncurrent,
            income_taxes_noncurrent,
            operating_lease_liabilities,
            other_ncl,
        )
    ]
    equity = series(facts, ["StockholdersEquity"], ends, False)
    retained = series(
        facts, ["RetainedEarningsAccumulatedDeficit"], ends, False
    )
    apic = series(
        facts, ["CommonStocksIncludingAdditionalPaidInCapital"], ends, False
    )
    aoci = series(
        facts, ["AccumulatedOtherComprehensiveIncomeLossNetOfTax"], ends, False
    )

    total_debt = [
        (dc or 0) + (cp or 0) + (dn or 0)
        for dc, cp, dn in zip(debt_current, commercial_paper, debt_noncurrent)
    ]
    # Caja neta comparable: excluye inversiones no negociables y suma deuda corriente.
    net_cash = [
        (c or 0) + (mc or 0) - (td or 0)
        for c, mc, td in zip(cash, marketable_current, total_debt)
    ]

    return {
        "cash": cash,
        "marketable_securities_current": marketable_current,
        "accounts_receivable": ar,
        "inventory": inventory,
        "other_current_assets": other_current_assets,
        "current_assets": current_assets,
        "non_marketable_securities": non_marketable,
        "deferred_tax_assets": deferred_tax_assets,
        "ppe": ppe,
        "operating_lease_assets": operating_lease_assets,
        "goodwill": goodwill,
        "intangibles": intangibles,
        "other_noncurrent_assets": other_noncurrent_assets,
        "total_assets": total_assets,
        "accounts_payable": ap,
        "accrued_compensation": accrued_comp,
        "accrued_liabilities": accrued_liab,
        "accrued_revenue_share": accrued_revenue_share,
        "deferred_revenue_current": deferred_rev,
        "current_liabilities": current_liabilities,
        "debt_current": debt_current,
        "debt_noncurrent": debt_noncurrent,
        "commercial_paper": commercial_paper,
        "income_taxes_noncurrent": income_taxes_noncurrent,
        "deferred_income_taxes": deferred_income_taxes,
        "operating_lease_liabilities": operating_lease_liabilities,
        "other_noncurrent_liabilities": other_ncl,
        "total_liabilities": total_liabilities,
        "equity": equity,
        "retained_earnings": retained,
        "additional_paid_in_capital": apic,
        "accumulated_other_comprehensive_income": aoci,
        "total_debt": total_debt,
        "net_cash": net_cash,
    }


def build_cashflow(
    facts: dict,
    ends: list[str],
    days=(80, 100),
    quarterly: bool = True,
) -> dict:
    """Construye el flujo de caja.

    Los 10-Q de NVDA reportan el flujo de caja solo de forma acumulada (3M, 6M,
    9M), no trimestre a trimestre. Con ``quarterly=True`` se derivan Q2 y Q3
    restando los acumulados: Q2 = 6M − Q1, Q3 = 9M − 6M.
    """

    def flow(tags: list[str]) -> list[float | None]:
        if not quarterly:
            return series(facts, tags, ends, True, days=days)
        ytd = series(facts, tags, ends, True, days=(80, 300))
        out: list[float | None] = []
        previous: float | None = None
        for i, value in enumerate(ytd):
            if value is None:
                out.append(None)
            elif i == 0:
                out.append(value)
            else:
                out.append(value - previous if previous is not None else None)
            if value is not None:
                previous = value
        return out

    cfo = flow(["NetCashProvidedByUsedInOperatingActivities"])
    capex = flow(
        ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]
    )
    cfi = flow(["NetCashProvidedByUsedInInvestingActivities"])
    cff = flow(["NetCashProvidedByUsedInFinancingActivities"])
    dividends = flow(["PaymentsOfDividends", "DividendsCommonStockCash"])
    buybacks = flow(["PaymentsForRepurchaseOfCommonStock"])
    da = flow(["DepreciationDepletionAndAmortization"])
    sbc = flow(["ShareBasedCompensation"])
    change = flow(
        [
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
            "CashAndCashEquivalentsPeriodIncreaseDecrease",
        ]
    )
    fcf = [
        (o - c) if o is not None and c is not None else None
        for o, c in zip(cfo, capex)
    ]
    return {
        "cfo": cfo,
        "capex": capex,
        "fcf": fcf,
        "cfi": cfi,
        "cff": cff,
        "dividends": dividends,
        "buybacks": buybacks,
        "depreciation_amortization": da,
        "share_based_comp": sbc,
        "change_in_cash": change,
    }


def get_instance(accn: str, label: str, refresh: bool) -> bytes:
    accn_path = accn.replace("-", "")
    base = f"{ARCHIVE_BASE}/{accn_path}"
    index = json.loads(http_get(f"{base}/index.json", DATA_DIR / f"index_{label}.json", refresh))
    files = [
        item["name"]
        for item in index.get("directory", {}).get("item", [])
        if item["name"].endswith("_htm.xml")
    ]
    if not files:
        raise SystemExit(f"No se encontró la instancia XBRL del 10-Q {accn}")
    return http_get(f"{base}/{files[0]}", DATA_DIR / f"10q_{label}.xml", refresh)


def parse_instance(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    contexts: dict[str, dict] = {}
    for ctx in root.findall(XBRL_NS + "context"):
        period = ctx.find(XBRL_NS + "period")
        if period is None:
            continue
        start = period.findtext(XBRL_NS + "startDate")
        end = period.findtext(XBRL_NS + "endDate") or period.findtext(XBRL_NS + "instant")
        dims: dict[str, str] = {}
        for member in ctx.iter():
            if member.tag.endswith("explicitMember"):
                dim = (member.get("dimension") or "").split(":")[-1]
                val = (member.text or "").split(":")[-1]
                if dim and val:
                    dims[dim] = val
        contexts[ctx.get("id", "")] = {"start": start, "end": end, "dims": dims}

    facts = []
    for fact in root:
        tag = fact.tag.split("}")[-1]
        if tag not in (
            "Revenues",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "OperatingIncomeLoss",
        ):
            continue
        ctx = contexts.get(fact.get("contextRef", ""))
        if not ctx:
            continue
        try:
            value = float(fact.text)
        except (TypeError, ValueError):
            continue
        facts.append({"tag": tag, **ctx, "val": value})
    return facts


def find_start(facts: list[dict], end: str, days: tuple[int, int]) -> str:
    for fact in facts:
        if (
            fact["tag"]
            not in ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
            or fact["end"] != end
            or fact["dims"]
            or not fact["start"]
        ):
            continue
        if days[0] <= (_days(fact["start"], end) or 0) <= days[1]:
            return fact["start"]
    raise SystemExit(f"No se encontró el inicio del periodo {end} en la instancia 10-Q")


def seg_value(facts: list[dict], tag: str, start: str, end: str, dim: str, member: str):
    candidates = [
        fact
        for fact in facts
        if fact["tag"] == tag
        and fact["start"] == start
        and fact["end"] == end
        and fact["dims"].get(dim) == member
    ]
    if not candidates:
        return None
    # Prefer the segment total (fewest dimensions) over product subcomponents.
    return min(candidates, key=lambda fact: len(fact["dims"]))["val"]


def build_segments(xml_bytes: bytes, q3_end: str, prior_end: str) -> dict:
    facts = parse_instance(xml_bytes)
    q3_start = find_start(facts, q3_end, (80, 100))
    prior_start = find_start(facts, prior_end, (80, 100))
    ytd_start = find_start(facts, q3_end, (260, 290))
    prior_ytd_start = find_start(facts, prior_end, (260, 290))

    def period(tag, start, end, labels, dim):
        values = [seg_value(facts, tag, start, end, dim, member) for _, member in labels]
        if tag == "Revenues" and all(value is None for value in values):
            values = [
                seg_value(
                    facts,
                    "RevenueFromContractWithCustomerExcludingAssessedTax",
                    start,
                    end,
                    dim,
                    member,
                )
                for _, member in labels
            ]
        return values

    reportable = {
        "labels": [label for label, _ in REPORTABLE_SEGMENTS],
        "revenue": {
            "q3_fy_current": period("Revenues", q3_start, q3_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
            "q3_fy_prior": period("Revenues", prior_start, prior_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
            "ytd_current": period("Revenues", ytd_start, q3_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
            "ytd_prior": period("Revenues", prior_ytd_start, prior_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
        },
        "operating_income": {
            "q3_fy_current": period("OperatingIncomeLoss", q3_start, q3_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
            "q3_fy_prior": period("OperatingIncomeLoss", prior_start, prior_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
            "ytd_current": period("OperatingIncomeLoss", ytd_start, q3_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
            "ytd_prior": period("OperatingIncomeLoss", prior_ytd_start, prior_end, REPORTABLE_SEGMENTS, REPORTABLE_AXIS),
        },
    }

    market = {
        "labels": [label for label, _ in MARKET_PLATFORMS],
        "revenue": {
            "q3_fy_current": period("Revenues", q3_start, q3_end, MARKET_PLATFORMS, MARKET_AXIS),
            "q3_fy_prior": period("Revenues", prior_start, prior_end, MARKET_PLATFORMS, MARKET_AXIS),
            "ytd_current": period("Revenues", ytd_start, q3_end, MARKET_PLATFORMS, MARKET_AXIS),
            "ytd_prior": period("Revenues", prior_ytd_start, prior_end, MARKET_PLATFORMS, MARKET_AXIS),
        },
    }

    geography = {
        "labels": [label for label, _ in GEOGRAPHIES],
        "revenue": {
            "q3_fy_current": period("Revenues", q3_start, q3_end, GEOGRAPHIES, GEO_AXIS),
            "q3_fy_prior": period("Revenues", prior_start, prior_end, GEOGRAPHIES, GEO_AXIS),
            "ytd_current": period("Revenues", ytd_start, q3_end, GEOGRAPHIES, GEO_AXIS),
            "ytd_prior": period("Revenues", prior_ytd_start, prior_end, GEOGRAPHIES, GEO_AXIS),
        },
    }

    return {
        "reportable": reportable,
        "market_platform": market,
        "geography": geography,
        "periods": {
            "q3_current": {"start": q3_start, "end": q3_end},
            "q3_prior": {"start": prior_start, "end": prior_end},
            "ytd_current": {"start": ytd_start, "end": q3_end},
            "ytd_prior": {"start": prior_ytd_start, "end": prior_end},
        },
        "note": COMPANY.quarterly.get(
            "note",
            "Segmentos reportables según la última presentación de la compañía.",
        ),
    }


def reconcile_segments(segments: dict, totals_rev: dict, totals_op: dict) -> None:
    """Add a Hedging/other row so segment revenue reconciles to the total."""
    labels = segments["reportable"]["labels"]
    rev = segments["reportable"]["revenue"]
    op = segments["reportable"]["operating_income"]
    rev_diff = {}
    op_diff = {}
    for key, total in totals_rev.items():
        values = rev.get(key, [])
        if total is not None and values and all(v is not None for v in values):
            rev_diff[key] = total - sum(values)
    for key, total in totals_op.items():
        values = op.get(key, [])
        if total is not None and values and all(v is not None for v in values):
            op_diff[key] = total - sum(values)
    if any(abs(v) > 1e6 for v in rev_diff.values()):
        labels.append("Hedging / other")
        for key in rev:
            rev[key].append(rev_diff.get(key))
        for key in op:
            op[key].append(op_diff.get(key))


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def money(value: float | None) -> str:
    return "—" if value is None else f"{value / 1e9:,.1f} B"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NVIDIA quarterly XBRL from the SEC")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache and re-download")
    parser.add_argument("--offline", action="store_true", help="use only the local cache")
    parser.add_argument(
        "--output",
        type=Path,
        default=OUT_PATH,
        help="normalized JSON output path",
    )
    args = parser.parse_args(argv)
    CLIENT.offline = args.offline

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    warning = CLIENT.warning()
    if warning:
        log(f"⚠️  {warning}\n")

    log("Descargando companyfacts y submissions…")
    companyfacts = json.loads(http_get(COMPANYFACTS_URL, DATA_DIR / "companyfacts.json", args.refresh))
    submissions = json.loads(http_get(SUBMISSIONS_URL, DATA_DIR / "submissions.json", args.refresh))
    gaap = companyfacts["facts"]["us-gaap"]

    rows = latest_10qs(submissions, 4)
    if len(rows) < 4:
        raise SystemExit("No hay suficientes 10-Q para construir el comparativo anual.")
    current_rows = rows[-3:]
    prior_row = min(
        rows,
        key=lambda r: abs(
            (
                date.fromisoformat(r["report"])
                - (date.fromisoformat(current_rows[-1]["report"]) - timedelta(days=365))
            ).days
        ),
    )

    ends = [r["report"] for r in current_rows]
    prior_end = prior_row["report"]
    labels = [quarter_label(end, COMPANY.fiscal_year_end_month) for end in ends]

    log(f"Trimestres: {', '.join(f'{l} ({e})' for l, e in zip(labels, ends))}")
    log(f"Comparativo: {prior_row['report']}")

    income = build_income(gaap, ends)
    balance = build_balance(gaap, ends)
    cashflow = build_cashflow(gaap, ends)

    ytd_end = ends[-1]
    revenue_entries = []
    for revenue_tag in ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"):
        revenue_entries.extend(
            {
                "tag": revenue_tag,
                "start": x.get("start"),
                "end": x.get("end"),
                "dims": {},
            }
            for x in gaap.get(revenue_tag, {}).get("units", {}).get("USD", [])
        )
    ytd_start = find_start(revenue_entries, ytd_end, (260, 290))
    ytd_income = build_income(gaap, [ytd_end], days=(260, 290))
    ytd_cashflow = build_cashflow(gaap, [ytd_end], days=(260, 290), quarterly=False)

    prior_income = build_income(gaap, [prior_end])
    prior_balance = build_balance(gaap, [prior_end])
    prior_ytd_income = build_income(gaap, [prior_end], days=(260, 290))
    prior_ytd_cashflow = build_cashflow(gaap, [prior_end], days=(260, 290), quarterly=False)

    log("Descargando la instancia XBRL del 10-Q más reciente…")
    latest = current_rows[-1]
    label = compact_quarter_label(latest["report"], COMPANY.fiscal_year_end_month)
    instance = get_instance(latest["accn"], label, args.refresh)
    segments = build_segments(instance, latest["report"], prior_end)
    reconcile_segments(
        segments,
        {
            "q3_fy_current": income["revenue"][-1],
            "q3_fy_prior": prior_income["revenue"][0],
            "ytd_current": ytd_income["revenue"][0],
            "ytd_prior": prior_ytd_income["revenue"][0],
        },
        {
            "q3_fy_current": income["operating_income"][-1],
            "q3_fy_prior": prior_income["operating_income"][0],
            "ytd_current": ytd_income["operating_income"][0],
            "ytd_prior": prior_ytd_income["operating_income"][0],
        },
    )

    # ---------- Validaciones ----------
    checks = []
    for i, end in enumerate(ends):
        assets = balance["total_assets"][i]
        liab = balance["total_liabilities"][i]
        eq = balance["equity"][i]
        checks.append(
            check(
                f"Balance A=L+E {end}",
                assets is not None and liab is not None and eq is not None and abs(assets - (liab + eq)) < 1e6,
                f"activos {money(assets)} vs pasivos+patrimonio {money((liab or 0) + (eq or 0))}",
            )
        )
    # Tolerancia de USD 2 M: la SEC publica los estados en millones y la suma
    # de trimestres puede diferir del acumulado por redondeo de 1 unidad.
    tol = 2e6
    q_rev = sum(v for v in income["revenue"] if v is not None)
    checks.append(
        check(
            "Ingresos Q1–Q3 = 9M",
            ytd_income["revenue"][0] is not None and abs(q_rev - ytd_income["revenue"][0]) < tol,
            f"suma trimestral {money(q_rev)} vs 9M {money(ytd_income['revenue'][0])}",
        )
    )
    q_net = sum(v for v in income["net_income"] if v is not None)
    checks.append(
        check(
            "Ganancia neta Q1–Q3 = 9M",
            ytd_income["net_income"][0] is not None and abs(q_net - ytd_income["net_income"][0]) < tol,
            f"suma trimestral {money(q_net)} vs 9M {money(ytd_income['net_income'][0])}",
        )
    )
    totals_by_key = {
        "q3_fy_current": income["revenue"][-1],
        "q3_fy_prior": prior_income["revenue"][0],
        "ytd_current": ytd_income["revenue"][0],
        "ytd_prior": prior_ytd_income["revenue"][0],
    }
    for key, total in totals_by_key.items():
        seg_total = sum(v for v in segments["reportable"]["revenue"][key] if v is not None)
        checks.append(
            check(
                f"Segmentos suman ingresos ({key})",
                total is not None and abs(seg_total - total) < tol,
                f"segmentos {money(seg_total)} vs total {money(total)}",
            )
        )
    mkt_labels = segments["market_platform"]["labels"]
    mkt = segments["market_platform"]["revenue"]["q3_fy_current"]
    if "Data Center" in mkt_labels and "Hyperscale" in mkt_labels:
        dc_idx = mkt_labels.index("Data Center")
        hs_idx = mkt_labels.index("Hyperscale")
        acie_idx = next(
            (i for i, label in enumerate(mkt_labels) if "AI Clouds" in label), None
        )
        if acie_idx is not None:
            checks.append(
                check(
                    "Data Center = Hyperscale + ACIE (Q3)",
                    mkt[dc_idx] is not None
                    and mkt[hs_idx] is not None
                    and mkt[acie_idx] is not None
                    and abs(mkt[dc_idx] - (mkt[hs_idx] + mkt[acie_idx])) < tol,
                    f"Data Center {money(mkt[dc_idx])} vs Hyperscale+ACIE "
                    f"{money((mkt[hs_idx] or 0) + (mkt[acie_idx] or 0))}",
                )
            )
        mkt_total = sum(v for v in mkt if v is not None) - (mkt[dc_idx] or 0)
    else:
        mkt_total = sum(v for v in mkt if v is not None)
    if mkt:
        checks.append(
            check(
                "Mercado = ingresos Q3",
                income["revenue"][-1] is not None
                and abs(mkt_total - income["revenue"][-1]) < tol,
                f"mercado {money(mkt_total)} vs total {money(income['revenue'][-1])}",
            )
        )
    geo = segments["geography"]["revenue"]["q3_fy_current"]
    geo_available = any(v is not None for v in geo)
    geo_diff = None
    if geo_available:
        geo_total = sum(v for v in geo if v is not None)
        total_rev = income["revenue"][-1]
        geo_diff = abs(geo_total - total_rev) if total_rev is not None else None
        checks.append(
            check(
                "Geografía reconcilia con ingresos Q3",
                total_rev is not None and geo_diff is not None
                and geo_diff < max(tol, total_rev * 0.005),
                f"geografía {money(geo_total)} vs total {money(total_rev)} "
                f"(diferencia {money(geo_diff)})",
            )
        )

    warnings = []
    if not geo_available:
        warnings.append(
            "El 10-Q no desglosa ingresos por país; se muestran las regiones reportables."
        )
    elif geo_diff is not None and geo_diff > tol:
        warnings.append(
            "La desagregación geográfica excluye partidas de hedging/other; "
            "la tabla reconcilia con una tolerancia de 0.5%."
        )
    if abs((date.fromisoformat(ends[-1]) - date.fromisoformat(prior_end)).days - 364) > 1:
        warnings.append(
            f"El comparativo anual usa {prior_end}, que no cae exactamente 364 días antes de {ends[-1]}."
        )
    if any(c["ok"] is False for c in checks):
        warnings.append("Una o más validaciones fallaron; revisa los checks antes de publicar.")

    output = {
        "company": companyfacts.get("entityName", "Alphabet Inc."),
        "ticker": "GOOGL",
        "cik": CIK,
        "source": "SEC XBRL companyfacts + 10-Q instance",
        "generated_at": date.today().isoformat(),
        "currency": "USD",
        "latest_10q": {
            "label": labels[-1],
            "end": latest["report"],
            "filed": latest["filed"],
            "accn": latest["accn"],
            "document": latest["document"],
        },
        "periods": [
            {
                "label": label,
                "end": row["report"],
                "filed": row["filed"],
                "accn": row["accn"],
                "form": row["form"],
            }
            for label, row in zip(labels, current_rows)
        ],
        "prior_year_q3": {
            "end": prior_row["report"],
            "filed": prior_row["filed"],
            "accn": prior_row["accn"],
        },
        "ytd": {
            "label": f"9M {fiscal_year_label(ends[-1], COMPANY.fiscal_year_end_month)}",
            "start": ytd_start,
            "end": ytd_end,
        },
        "income": income,
        "balance": balance,
        "cashflow": cashflow,
        "ytd_income": {key: value[0] for key, value in ytd_income.items()},
        "ytd_cashflow": {key: value[0] for key, value in ytd_cashflow.items()},
        "prior_year": {
            "income": {key: value[0] for key, value in prior_income.items()},
            "balance": {key: value[0] for key, value in prior_balance.items()},
            "ytd_income": {key: value[0] for key, value in prior_ytd_income.items()},
            "ytd_cashflow": {key: value[0] for key, value in prior_ytd_cashflow.items()},
        },
        "segments": segments,
        "meta": {
            "shares_outstanding": None,
            "note_q4_weeks": (
                "Q1–Q3 FY2026 son los últimos 10-Q; Q4 FY2026 se reportará en el 10-K."
            ),
        },
        "validation": {
            "ok": all(c["ok"] for c in checks),
            "checks": checks,
            "warnings": warnings,
        },
    }

    # Shares outstanding (dei) para valoración y market cap.
    dei = companyfacts.get("facts", {}).get("dei", {})
    shares = dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    if shares:
        latest_share = max(shares, key=lambda x: (x.get("end", ""), x.get("filed", "")))
        output["meta"]["shares_outstanding"] = latest_share.get("val")
        output["meta"]["shares_outstanding_as_of"] = latest_share.get("end")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

    log("")
    log(f"{'Trimestre':<14}{'Ingresos':>14}{'Ganancia neta':>16}{'EPS':>8}")
    for i, label in enumerate(labels):
        eps = income["eps_diluted"][i]
        log(
            f"{label:<14}{money(income['revenue'][i]):>14}"
            f"{money(income['net_income'][i]):>16}"
            f"{(f'{eps:,.2f}' if eps is not None else '—'):>8}"
        )
    log("")
    for item in checks:
        log(f"{'✅' if item['ok'] else '❌'} {item['name']}: {item['detail']}")
    for warning in warnings:
        log(f"⚠️  {warning}")
    log("")
    log(f"Guardado: {out_path}")
    return 0 if output["validation"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
