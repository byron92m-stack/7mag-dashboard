#!/usr/bin/env python3
"""Descarga y normaliza los trimestres recientes de Microsoft Corporation (MSFT).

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

COMPANY = get_company("MSFT")
CIK = COMPANY.cik
CIK_INT = COMPANY.cik_int
ROOT = paths.ROOT
DATA_DIR = paths.raw_dir("MSFT")
OUT_PATH = paths.quarters_path("MSFT")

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
    opex = series(facts, ["OperatingExpenses"], ends, True, days=days)
    opex = [
        o if o is not None else ((r or 0) + (s or 0) if r is not None or s is not None else None)
        for o, r, s in zip(opex, rd, sga)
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
    short_term_investments = series(facts, ["ShortTermInvestments"], ends, False)
    ar = series(facts, ["AccountsReceivableNetCurrent"], ends, False)
    inventory = series(facts, ["InventoryNet"], ends, False)
    other_ca = series(facts, ["OtherAssetsCurrent"], ends, False)
    current_assets = series(facts, ["AssetsCurrent"], ends, False)
    ppe = series(facts, ["PropertyPlantAndEquipmentNet"], ends, False)
    operating_lease_assets = series(
        facts, ["OperatingLeaseRightOfUseAsset"], ends, False
    )
    long_term_investments = series(
        facts, ["LongTermInvestments", "EquityMethodInvestments"], ends, False
    )
    goodwill = series(facts, ["Goodwill"], ends, False)
    goodwill = [v if v is not None else 0.0 for v in goodwill]
    intangibles = series(
        facts,
        ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
        ends,
        False,
    )
    other_nca = series(facts, ["OtherAssetsNoncurrent"], ends, False)
    total_assets = series(facts, ["Assets"], ends, False)

    ap = series(facts, ["AccountsPayableCurrent"], ends, False)
    debt_current = series(facts, ["LongTermDebtCurrent", "DebtCurrent"], ends, False)
    commercial_paper = series(facts, ["CommercialPaper"], ends, False)
    commercial_paper = [v if v is not None else 0.0 for v in commercial_paper]
    accrued_compensation = series(
        facts, ["EmployeeRelatedLiabilitiesCurrent"], ends, False
    )
    short_term_income_taxes = series(
        facts, ["AccruedIncomeTaxesCurrent"], ends, False
    )
    short_term_unearned_revenue = series(
        facts, ["ContractWithCustomerLiabilityCurrent"], ends, False
    )
    other_cl = series(facts, ["OtherLiabilitiesCurrent"], ends, False)
    current_liabilities = series(facts, ["LiabilitiesCurrent"], ends, False)
    debt_noncurrent = series(
        facts, ["LongTermDebtNoncurrent", "LongTermDebt"], ends, False
    )
    long_term_income_taxes = series(
        facts, ["AccruedIncomeTaxesNoncurrent"], ends, False
    )
    long_term_unearned_revenue = series(
        facts, ["ContractWithCustomerLiabilityNoncurrent"], ends, False
    )
    deferred_income_taxes = series(
        facts, ["DeferredIncomeTaxLiabilitiesNet"], ends, False
    )
    operating_lease_liabilities = series(
        facts, ["OperatingLeaseLiabilityNoncurrent"], ends, False
    )
    other_ncl = series(facts, ["OtherLiabilitiesNoncurrent"], ends, False)
    total_liabilities = series(facts, ["Liabilities"], ends, False)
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
    # Caja neta comparable: efectivo + inversiones a corto plazo - deuda total.
    net_cash = [
        (c or 0) + (sti or 0) - (td or 0)
        for c, sti, td in zip(cash, short_term_investments, total_debt)
    ]

    return {
        "cash": cash,
        "short_term_investments": short_term_investments,
        "accounts_receivable": ar,
        "inventory": inventory,
        "other_current_assets": other_ca,
        "current_assets": current_assets,
        "ppe": ppe,
        "operating_lease_assets": operating_lease_assets,
        "long_term_investments": long_term_investments,
        "goodwill": goodwill,
        "intangibles": intangibles,
        "other_noncurrent_assets": other_nca,
        "total_assets": total_assets,
        "accounts_payable": ap,
        "debt_current": debt_current,
        "commercial_paper": commercial_paper,
        "accrued_compensation": accrued_compensation,
        "short_term_income_taxes": short_term_income_taxes,
        "short_term_unearned_revenue": short_term_unearned_revenue,
        "other_current_liabilities": other_cl,
        "current_liabilities": current_liabilities,
        "debt_noncurrent": debt_noncurrent,
        "long_term_income_taxes": long_term_income_taxes,
        "long_term_unearned_revenue": long_term_unearned_revenue,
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


def build_cashflow_sequence(
    facts: dict, ytd_ends: list[str], annual_end: str
) -> dict:
    """Deriva Q2, Q3, Q4 y Q1-next desde acumulados 3M/6M/9M y el 10-K.

    ``ytd_ends`` debe ser [Q1, Q2, Q3, Q1-next]. Q4 = anual − 9M.
    """
    specs = {
        "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
        "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"],
        "cfi": ["NetCashProvidedByUsedInInvestingActivities"],
        "cff": ["NetCashProvidedByUsedInFinancingActivities"],
        "dividends": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
        "buybacks": ["PaymentsForRepurchaseOfCommonStock"],
        "depreciation_amortization": [
            "DepreciationDepletionAndAmortization",
            "Depreciation",
        ],
        "share_based_comp": ["ShareBasedCompensation"],
        "change_in_cash": [
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
            "CashAndCashEquivalentsPeriodIncreaseDecrease",
        ],
    }
    out: dict[str, list[float | None]] = {}
    for key, tags in specs.items():
        ytd = series(facts, tags, ytd_ends, True, days=(80, 300))
        annual = series(facts, tags, [annual_end], True, days=(350, 380))[0]
        if all(v is not None for v in ytd) and annual is not None:
            out[key] = [
                ytd[1] - ytd[0],
                ytd[2] - ytd[1],
                annual - ytd[2],
                ytd[3],
            ]
        else:
            out[key] = [None, None, None, None]
    out["fcf"] = [
        (o - c) if o is not None and c is not None else None
        for o, c in zip(out["cfo"], out["capex"])
    ]
    return out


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


def find_ytd_start(facts: list[dict], end: str) -> str:
    """YTD start for a 10-Q: 9M, 6M or 3M (Microsoft may file Q1)."""
    for window in ((260, 290), (170, 200), (80, 100)):
        try:
            return find_start(facts, end, window)
        except SystemExit:
            continue
    raise SystemExit(f"No se encontró un periodo YTD para {end}")


def seg_value(facts: list[dict], tag: str, start: str, end: str, dim: str, member: str):
    for fact in facts:
        if (
            fact["tag"] == tag
            and fact["start"] == start
            and fact["end"] == end
            and fact["dims"].get(dim) == member
        ):
            return fact["val"]
    return None


def build_segments(xml_bytes: bytes, q3_end: str, prior_end: str) -> dict:
    facts = parse_instance(xml_bytes)
    q3_start = find_start(facts, q3_end, (80, 100))
    prior_start = find_start(facts, prior_end, (80, 100))
    ytd_start = find_ytd_start(facts, q3_end)
    prior_ytd_start = find_ytd_start(facts, prior_end)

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


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def money(value: float | None) -> str:
    return "—" if value is None else f"{value / 1e9:,.1f} B"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Microsoft quarterly XBRL from the SEC")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--output", type=Path, default=OUT_PATH)
    args = parser.parse_args(argv)
    CLIENT.offline = args.offline

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    warning = CLIENT.warning()
    if warning:
        log(f"⚠️  {warning}\n")

    log("Descargando companyfacts y submissions…")
    companyfacts = json.loads(
        http_get(COMPANYFACTS_URL, DATA_DIR / "companyfacts.json", args.refresh)
    )
    submissions = json.loads(
        http_get(SUBMISSIONS_URL, DATA_DIR / "submissions.json", args.refresh)
    )
    gaap = companyfacts["facts"]["us-gaap"]

    rows = latest_10qs(submissions, 4)
    if len(rows) < 4:
        raise SystemExit("No hay suficientes 10-Q para construir el comparativo.")

    # El último 10-Q de Microsoft puede ser Q1 del nuevo año fiscal. En ese caso
    # derivamos Q4 desde el 10-K para mantener una serie continua.
    latest = rows[-1]
    prior_row = rows[0]
    all_ends = [row["report"] for row in rows]
    labels_all = [
        quarter_label(end, COMPANY.fiscal_year_end_month) for end in all_ends
    ]

    recent = submissions["filings"]["recent"]
    annual_row = None
    for form, report, filed, accn, document in zip(
        recent["form"],
        recent["reportDate"],
        recent["filingDate"],
        recent["accessionNumber"],
        recent["primaryDocument"],
    ):
        if form == "10-K":
            annual_row = {
                "report": report,
                "filed": filed,
                "accn": accn,
                "document": document,
            }
            break
    if not annual_row:
        raise SystemExit("No se encontró el 10-K más reciente.")

    log(f"Trimestres: {', '.join(f'{l} ({e})' for l, e in zip(labels_all, all_ends))}")
    log(f"Q4 derivado desde el 10-K: {annual_row['report']}")

    income_all = build_income(gaap, all_ends)
    balance_all = build_balance(gaap, all_ends)
    cash_seq = build_cashflow_sequence(gaap, all_ends, annual_row["report"])

    annual_income = build_income(
        gaap, [annual_row["report"]], days=(350, 380)
    )
    annual_balance = build_balance(gaap, [annual_row["report"]])
    annual_cashflow = build_cashflow(
        gaap, [annual_row["report"]], days=(350, 380), quarterly=False
    )

    # Q4 = FY − (Q1 + Q2 + Q3)
    q4_income: dict[str, float | None] = {}
    for key, values in income_all.items():
        q1, q2, q3 = values[0], values[1], values[2]
        annual = annual_income[key][0]
        q4_income[key] = (
            annual - (q1 + q2 + q3)
            if all(v is not None for v in (q1, q2, q3, annual))
            else None
        )

    income = {
        key: [values[1], values[2], q4_income[key], values[3]]
        for key, values in income_all.items()
    }
    balance = {
        key: [values[1], values[2], annual_balance[key][0], values[3]]
        for key, values in balance_all.items()
    }
    cashflow = cash_seq

    prior_income = {key: values[0] for key, values in income_all.items()}
    prior_balance = {key: values[0] for key, values in balance_all.items()}
    prior_cashflow = build_cashflow(
        gaap, [prior_row["report"]], quarterly=False
    )

    ytd_income_full = build_income(gaap, [latest["report"]])
    ytd_cashflow_full = build_cashflow(
        gaap, [latest["report"]], quarterly=False
    )
    ytd_income = {key: value[0] for key, value in ytd_income_full.items()}
    ytd_cashflow = {key: value[0] for key, value in ytd_cashflow_full.items()}

    log("Descargando la instancia XBRL del 10-Q más reciente…")
    label = compact_quarter_label(
        latest["report"], COMPANY.fiscal_year_end_month
    )
    instance = get_instance(latest["accn"], label, args.refresh)
    segments = build_segments(instance, latest["report"], prior_row["report"])

    # ---------- Validaciones ----------
    checks = []
    for i, label_q in enumerate(
        [
            labels_all[1],
            labels_all[2],
            quarter_label(annual_row["report"], COMPANY.fiscal_year_end_month),
            labels_all[3],
        ]
    ):
        assets = balance["total_assets"][i]
        liab = balance["total_liabilities"][i]
        eq = balance["equity"][i]
        checks.append(
            check(
                f"Balance A=L+E {label_q}",
                assets is not None
                and liab is not None
                and eq is not None
                and abs(assets - (liab + eq)) < 1e6,
                f"activos {money(assets)} vs pasivos+patrimonio {money((liab or 0) + (eq or 0))}",
            )
        )

    tol = 2e6
    annual_rev = annual_income["revenue"][0]
    sum_rev = (
        income_all["revenue"][0]
        + income_all["revenue"][1]
        + income_all["revenue"][2]
        + q4_income["revenue"]
    )
    checks.append(
        check(
            "Q1+Q2+Q3+Q4 = ingresos FY del 10-K",
            annual_rev is not None and abs(sum_rev - annual_rev) < tol,
            f"suma {money(sum_rev)} vs 10-K {money(annual_rev)}",
        )
    )
    annual_cfo = annual_cashflow["cfo"][0]
    sum_cfo = (
        prior_cashflow["cfo"][0]
        + cashflow["cfo"][0]
        + cashflow["cfo"][1]
        + cashflow["cfo"][2]
    )
    checks.append(
        check(
            "Q1+Q2+Q3+Q4 = CFO FY del 10-K",
            annual_cfo is not None and abs(sum_cfo - annual_cfo) < 5e6,
            f"suma {money(sum_cfo)} vs 10-K {money(annual_cfo)}",
        )
    )

    seg_rev = sum(
        v
        for v in segments["reportable"]["revenue"]["q3_fy_current"]
        if v is not None
    )
    checks.append(
        check(
            "Segmentos reportables suman ingresos",
            segments["reportable"]["revenue"]["q3_fy_current"]
            and abs(seg_rev - income["revenue"][-1]) < tol,
            f"segmentos {money(seg_rev)} vs total {money(income['revenue'][-1])}",
        )
    )
    seg_op = sum(
        v
        for v in segments["reportable"]["operating_income"]["q3_fy_current"]
        if v is not None
    )
    if any(
        v is not None
        for v in segments["reportable"]["operating_income"]["q3_fy_current"]
    ):
        checks.append(
            check(
                "Segmentos reportables suman resultado operativo",
                abs(seg_op - income["operating_income"][-1]) < tol,
                f"segmentos {money(seg_op)} vs total {money(income['operating_income'][-1])}",
            )
        )

    warnings = []
    if any(c["ok"] is False for c in checks):
        warnings.append(
            "Una o más validaciones fallaron; revisa los checks antes de publicar."
        )

    output = {
        "company": companyfacts.get("entityName", "Microsoft Corporation"),
        "ticker": "MSFT",
        "cik": CIK,
        "source": "SEC XBRL companyfacts + 10-K + 10-Q instances",
        "generated_at": date.today().isoformat(),
        "currency": "USD",
        "latest_10q": {
            "label": labels_all[-1],
            "end": latest["report"],
            "filed": latest["filed"],
            "accn": latest["accn"],
            "document": latest["document"],
        },
        "periods": [
            {
                "label": labels_all[1],
                "end": rows[1]["report"],
                "filed": rows[1]["filed"],
                "accn": rows[1]["accn"],
                "form": rows[1]["form"],
            },
            {
                "label": labels_all[2],
                "end": rows[2]["report"],
                "filed": rows[2]["filed"],
                "accn": rows[2]["accn"],
                "form": rows[2]["form"],
            },
            {
                "label": quarter_label(
                    annual_row["report"], COMPANY.fiscal_year_end_month
                ),
                "end": annual_row["report"],
                "filed": annual_row["filed"],
                "accn": annual_row["accn"],
                "form": "10-K",
                "derived": True,
            },
            {
                "label": labels_all[3],
                "end": rows[3]["report"],
                "filed": rows[3]["filed"],
                "accn": rows[3]["accn"],
                "form": rows[3]["form"],
            },
        ],
        "prior_year_q3": {
            "end": prior_row["report"],
            "filed": prior_row["filed"],
            "accn": prior_row["accn"],
        },
        "ytd": {
            "label": f"{labels_all[-1]} (3M)",
            "start": None,
            "end": latest["report"],
            "redundant": True,
        },
        "income": income,
        "balance": balance,
        "cashflow": cashflow,
        "ytd_income": ytd_income,
        "ytd_cashflow": ytd_cashflow,
        "prior_year": {
            "income": prior_income,
            "balance": prior_balance,
            "ytd_income": {key: value for key, value in prior_income.items()},
            "ytd_cashflow": {key: value[0] for key, value in prior_cashflow.items()},
        },
        "segments": segments,
        "meta": {
            "shares_outstanding": None,
            "note_q4_weeks": (
                "Q4 FY2026 se deriva del 10-K (no hay 10-Q de Q4); "
                "Q1 FY2027 es el último 10-Q presentado."
            ),
        },
        "validation": {
            "ok": all(c["ok"] for c in checks),
            "checks": checks,
            "warnings": warnings,
        },
    }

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
    log(f"{'Trimestre':<18}{'Ingresos':>14}{'Ganancia neta':>16}{'EPS':>8}")
    for i, period in enumerate(output["periods"]):
        eps = income["eps_diluted"][i]
        log(
            f"{period['label']:<18}{money(income['revenue'][i]):>14}"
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
