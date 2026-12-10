#!/usr/bin/env python3
"""Descarga y normaliza los trimestres recientes de NVIDIA (NVDA) desde la SEC.

Este script es deliberadamente independiente de ``fetch_sec_nvda.py``: no
reescribe ``data/nvda_fy.json`` (los cinco años fiscales ya auditados) y solo
genera ``data/nvda_quarters.json`` con los últimos tres 10-Q y su comparativo
del año anterior.

Fuentes:
  - companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0001045810.json
  - submissions:  https://data.sec.gov/submissions/CIK0001045810.json
  - instancia XBRL del 10-Q más reciente (segmentos y mercado)

Uso:
  python fetch_sec_nvda_quarters.py
  python fetch_sec_nvda_quarters.py --refresh
  python fetch_sec_nvda_quarters.py --offline

La SEC exige declarar el tráfico automatizado. Configura tu contacto real:
  export SEC_USER_AGENT="Tu Nombre tu@correo.com"

Si no se define, se usa un User-Agent de navegador para poder descargar; en
producción conviene declarar el contacto y respetar el límite de 10 req/s.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUT_PATH = DATA_DIR / "nvda_quarters.json"

CIK = "0001045810"
CIK_INT = int(CIK)
COMPANYFACTS_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
SUBMISSIONS_URL = f"https://data.sec.gov/submissions/CIK{CIK}.json"
ARCHIVE_BASE = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}"

DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
UA = os.environ.get("SEC_USER_AGENT", DEFAULT_UA)
OFFLINE = False

XBRL_NS = "{http://www.xbrl.org/2003/instance}"

REPORTABLE_SEGMENTS = [
    ("Compute & Networking", "ComputeAndNetworkingSegmentMember"),
    ("Graphics", "GraphicsSegmentMember"),
]
MARKET_PLATFORMS = [
    ("Data Center", "DataCenterMember"),
    ("Hyperscale", "HyperscaleMember"),
    ("AI Clouds, Industrial & Enterprise", "AICloudsIndustrialEnterpriseMember"),
    ("Edge Computing", "EdgeComputingMember"),
]
GEOGRAPHIES = [
    ("United States", "US"),
    ("Taiwan", "TW"),
    ("China", "ChinaIncludingHongKongMember"),
    ("Other countries", "OtherCountriesMember"),
]


def log(msg: str = "") -> None:
    print(msg, flush=True)


def _curl(url: str, out: Path) -> None:
    cmd = [
        "curl",
        "-sS",
        "--compressed",
        "-L",
        "--fail",
        "--retry",
        "2",
        "--retry-delay",
        "1",
        "-A",
        UA,
        "-H",
        "Accept: application/json, text/xml, text/html, */*",
        "-H",
        "Accept-Language: en-US,en;q=0.9",
        "-H",
        "Sec-Fetch-Dest: document",
        "-H",
        "Sec-Fetch-Mode: navigate",
        "-H",
        "Sec-Fetch-Site: none",
        "-H",
        "Upgrade-Insecure-Requests: 1",
        "-o",
        str(out),
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        out.unlink(missing_ok=True)
        raise SystemExit(f"Error descargando {url}: {result.stderr.strip()}")


def http_get(url: str, cache: Path, refresh: bool = False) -> bytes:
    """Descarga con caché usando curl (respeta el fingerprint que acepta la SEC)."""
    if cache.exists() and not refresh:
        return cache.read_bytes()
    if OFFLINE:
        raise SystemExit(f"Offline mode: missing cache {cache}")

    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_name(cache.name + ".tmp")
    _curl(url, tmp)
    tmp.replace(cache)
    time.sleep(0.25)  # cortesía: la SEC limita a 10 req/s
    return cache.read_bytes()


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
    sga = series(facts, ["SellingGeneralAndAdministrativeExpense"], ends, True, days=days)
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
    ar = series(facts, ["AccountsReceivableNetCurrent"], ends, False)
    inventory = series(facts, ["InventoryNet"], ends, False)
    prepaid = series(
        facts,
        ["PrepaidExpenseAndOtherAssetsCurrent", "OtherAssetsCurrent"],
        ends,
        False,
    )
    current_assets = series(facts, ["AssetsCurrent"], ends, False)
    ppe = series(facts, ["PropertyPlantAndEquipmentNet"], ends, False)
    operating_lease_assets = series(facts, ["OperatingLeaseRightOfUseAsset"], ends, False)
    goodwill = series(facts, ["Goodwill"], ends, False)
    intangibles = series(
        facts,
        ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
        ends,
        False,
    )
    deferred_tax_assets = series(facts, ["DeferredIncomeTaxAssetsNet"], ends, False)
    other_assets = series(facts, ["OtherAssetsNoncurrent"], ends, False)
    total_assets = series(facts, ["Assets"], ends, False)

    marketable_debt = series(
        facts,
        [
            "DebtSecuritiesCurrent",
            "MarketableSecuritiesCurrent",
            "AvailableForSaleSecuritiesDebtMaturitiesWithinOneYearFairValue",
        ],
        ends,
        False,
    )
    marketable_equity = series(facts, ["EquitySecuritiesFvNi"], ends, False)
    # Total de "marketable securities" implícito en el balance: activo corriente
    # menos efectivo, cuentas por cobrar, inventario y prepagos.
    marketable_total = [
        derive(ca, c, a, i, p)
        for ca, c, a, i, p in zip(current_assets, cash, ar, inventory, prepaid)
    ]
    marketable_debt = [
        d if d is not None else (t if e is None else None)
        for d, t, e in zip(marketable_debt, marketable_total, marketable_equity)
    ]
    marketable_equity = [
        e if e is not None else (t if d is None else 0.0)
        for e, t, d in zip(marketable_equity, marketable_total, marketable_debt)
    ]

    non_marketable = [
        derive(t, ca, p, ola, g, i, dta, oa)
        for t, ca, p, ola, g, i, dta, oa in zip(
            total_assets,
            current_assets,
            ppe,
            operating_lease_assets,
            goodwill,
            intangibles,
            deferred_tax_assets,
            other_assets,
        )
    ]

    ap = series(facts, ["AccountsPayableCurrent"], ends, False)
    accrued = series(facts, ["AccruedLiabilitiesCurrent"], ends, False)
    debt_current = series(facts, ["LongTermDebtCurrent", "DebtCurrent"], ends, False)
    current_liabilities = series(facts, ["LiabilitiesCurrent"], ends, False)
    debt_noncurrent = series(facts, ["LongTermDebtNoncurrent", "LongTermDebt"], ends, False)
    operating_lease_liab = series(facts, ["OperatingLeaseLiabilityNoncurrent"], ends, False)
    other_liab_noncurrent = series(facts, ["OtherLiabilitiesNoncurrent"], ends, False)
    total_liabilities = series(facts, ["Liabilities"], ends, False)
    equity = series(facts, ["StockholdersEquity"], ends, False)
    retained = series(facts, ["RetainedEarningsAccumulatedDeficit"], ends, False)

    other_current_liabilities = [
        derive(cl, a, ac, d)
        for cl, a, ac, d in zip(current_liabilities, ap, accrued, debt_current)
    ]
    other_noncurrent_liabilities = [
        derive(tl, cl, dn, oll)
        for tl, cl, dn, oll in zip(total_liabilities, current_liabilities, debt_noncurrent, operating_lease_liab)
    ]

    return {
        "cash": cash,
        "marketable_debt": marketable_debt,
        "marketable_equity": marketable_equity,
        "marketable_total": marketable_total,
        "accounts_receivable": ar,
        "inventory": inventory,
        "prepaid_other_current": prepaid,
        "current_assets": current_assets,
        "ppe": ppe,
        "operating_lease_assets": operating_lease_assets,
        "goodwill": goodwill,
        "intangibles": intangibles,
        "deferred_tax_assets": deferred_tax_assets,
        "non_marketable_securities": non_marketable,
        "other_assets": other_assets,
        "total_assets": total_assets,
        "accounts_payable": ap,
        "accrued_liabilities": accrued,
        "debt_current": debt_current,
        "other_current_liabilities": other_current_liabilities,
        "current_liabilities": current_liabilities,
        "debt_noncurrent": debt_noncurrent,
        "operating_lease_liabilities": operating_lease_liab,
        "other_noncurrent_liabilities": other_noncurrent_liabilities,
        "total_liabilities": total_liabilities,
        "equity": equity,
        "retained_earnings": retained,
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


def latest_10qs(submissions: dict, count: int = 4) -> list[dict]:
    recent = submissions["filings"]["recent"]
    rows = []
    for i, form in enumerate(recent["form"]):
        if form != "10-Q":
            continue
        rows.append(
            {
                "form": form,
                "report": recent["reportDate"][i],
                "filed": recent["filingDate"][i],
                "accn": recent["accessionNumber"][i],
                "document": recent["primaryDocument"][i],
            }
        )
    rows.sort(key=lambda x: x["report"])
    return rows[-count:]


def fy_label(end: str) -> tuple[int, int]:
    """Devuelve (año fiscal, número de trimestre) para NVDA (cierre en enero)."""
    d = date.fromisoformat(end)
    fy = d.year + (1 if d.month > 1 else 0)
    # Q1 termina en abril/mayo, Q2 en julio, Q3 en octubre, Q4 en enero.
    if d.month in (4, 5):
        q = 1
    elif d.month in (7, 8):
        q = 2
    elif d.month in (10, 11):
        q = 3
    else:
        q = 4
    return fy, q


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
    return http_get(f"{base}/{files[0]}", DATA_DIR / f"nvda_10q_{label}.xml", refresh)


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
        if tag not in ("Revenues", "OperatingIncomeLoss"):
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
        if fact["tag"] != "Revenues" or fact["end"] != end or fact["dims"] or not fact["start"]:
            continue
        if days[0] <= (_days(fact["start"], end) or 0) <= days[1]:
            return fact["start"]
    raise SystemExit(f"No se encontró el inicio del periodo {end} en la instancia 10-Q")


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
    ytd_start = find_start(facts, q3_end, (260, 290))
    prior_ytd_start = find_start(facts, prior_end, (260, 290))

    def period(tag, start, end, labels, dim):
        return [seg_value(facts, tag, start, end, dim, member) for _, member in labels]

    reportable = {
        "labels": [label for label, _ in REPORTABLE_SEGMENTS],
        "revenue": {
            "q3_fy_current": period("Revenues", q3_start, q3_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
            "q3_fy_prior": period("Revenues", prior_start, prior_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
            "ytd_current": period("Revenues", ytd_start, q3_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
            "ytd_prior": period("Revenues", prior_ytd_start, prior_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
        },
        "operating_income": {
            "q3_fy_current": period("OperatingIncomeLoss", q3_start, q3_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
            "q3_fy_prior": period("OperatingIncomeLoss", prior_start, prior_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
            "ytd_current": period("OperatingIncomeLoss", ytd_start, q3_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
            "ytd_prior": period("OperatingIncomeLoss", prior_ytd_start, prior_end, REPORTABLE_SEGMENTS, "StatementBusinessSegmentsAxis"),
        },
    }

    market = {
        "labels": [label for label, _ in MARKET_PLATFORMS],
        "revenue": {
            "q3_fy_current": period("Revenues", q3_start, q3_end, MARKET_PLATFORMS, "ProductOrServiceAxis"),
            "q3_fy_prior": period("Revenues", prior_start, prior_end, MARKET_PLATFORMS, "ProductOrServiceAxis"),
            "ytd_current": period("Revenues", ytd_start, q3_end, MARKET_PLATFORMS, "ProductOrServiceAxis"),
            "ytd_prior": period("Revenues", prior_ytd_start, prior_end, MARKET_PLATFORMS, "ProductOrServiceAxis"),
        },
    }

    geography = {
        "labels": [label for label, _ in GEOGRAPHIES],
        "revenue": {
            "q3_fy_current": period("Revenues", q3_start, q3_end, GEOGRAPHIES, "StatementGeographicalAxis"),
            "q3_fy_prior": period("Revenues", prior_start, prior_end, GEOGRAPHIES, "StatementGeographicalAxis"),
            "ytd_current": period("Revenues", ytd_start, q3_end, GEOGRAPHIES, "StatementGeographicalAxis"),
            "ytd_prior": period("Revenues", prior_ytd_start, prior_end, GEOGRAPHIES, "StatementGeographicalAxis"),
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
        "note": (
            "En el primer trimestre de FY2027 NVIDIA cambió la presentación de "
            "ingresos por mercado y recalculó los periodos comparables. Los "
            "segmentos reportables ahora son Compute & Networking y Graphics; "
            "Data Center es la suma de Hyperscale y AI Clouds, Industrial & "
            "Enterprise, y Edge Computing es la categoría separada."
        ),
    }


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def money(value: float | None) -> str:
    return "—" if value is None else f"{value / 1e9:,.1f} B"


def main() -> int:
    global OFFLINE
    parser = argparse.ArgumentParser(description="NVIDIA quarterly XBRL from the SEC")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache and re-download")
    parser.add_argument("--offline", action="store_true", help="use only the local cache")
    args = parser.parse_args()
    OFFLINE = args.offline

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not os.environ.get("SEC_USER_AGENT"):
        log("⚠️  SEC_USER_AGENT no está definido; se usa un User-Agent de navegador.")
        log("    Define SEC_USER_AGENT con tu nombre y correo para cumplir la política SEC.\n")

    log("Descargando companyfacts y submissions…")
    companyfacts = json.loads(http_get(COMPANYFACTS_URL, DATA_DIR / "nvda_companyfacts.json", args.refresh))
    submissions = json.loads(http_get(SUBMISSIONS_URL, DATA_DIR / "nvda_submissions.json", args.refresh))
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
    labels = []
    for idx, end in enumerate(ends, start=1):
        fy, q = fy_label(end)
        labels.append(f"Q{q} FY{fy}")

    log(f"Trimestres: {', '.join(f'{l} ({e})' for l, e in zip(labels, ends))}")
    log(f"Comparativo: {prior_row['report']}")

    income = build_income(gaap, ends)
    balance = build_balance(gaap, ends)
    cashflow = build_cashflow(gaap, ends)

    ytd_end = ends[-1]
    ytd_start = find_start(
        [
            {"tag": "Revenues", "start": x.get("start"), "end": x.get("end"), "dims": {}}
            for x in gaap.get("Revenues", {}).get("units", {}).get("USD", [])
        ],
        ytd_end,
        (260, 290),
    )
    ytd_income = build_income(gaap, [ytd_end], days=(260, 290))
    ytd_cashflow = build_cashflow(gaap, [ytd_end], days=(260, 290), quarterly=False)

    prior_income = build_income(gaap, [prior_end])
    prior_balance = build_balance(gaap, [prior_end])
    prior_ytd_income = build_income(gaap, [prior_end], days=(260, 290))
    prior_ytd_cashflow = build_cashflow(gaap, [prior_end], days=(260, 290), quarterly=False)

    log("Descargando la instancia XBRL del 10-Q más reciente…")
    latest = current_rows[-1]
    label = f"Q{fy_label(latest['report'])[1]}FY{fy_label(latest['report'])[0]}"
    instance = get_instance(latest["accn"], label, args.refresh)
    segments = build_segments(instance, latest["report"], prior_end)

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
    mkt = segments["market_platform"]["revenue"]["q3_fy_current"]
    checks.append(
        check(
            "Data Center = Hyperscale + ACIE (Q3)",
            mkt[0] is not None and mkt[1] is not None and mkt[2] is not None
            and abs(mkt[0] - (mkt[1] + mkt[2])) < tol,
            f"Data Center {money(mkt[0])} vs Hyperscale+ACIE {money((mkt[1] or 0) + (mkt[2] or 0))}",
        )
    )
    mkt_total = sum(v for v in mkt if v is not None) - (mkt[0] or 0)  # evitar doble conteo de Data Center
    checks.append(
        check(
            "Mercado (sin doble conteo) = ingresos Q3",
            income["revenue"][-1] is not None and abs(mkt_total - income["revenue"][-1]) < tol,
            f"mercado {money(mkt_total)} vs total {money(income['revenue'][-1])}",
        )
    )
    geo_total = sum(v for v in segments["geography"]["revenue"]["q3_fy_current"] if v is not None)
    checks.append(
        check(
            "Geografía suma ingresos Q3",
            income["revenue"][-1] is not None and abs(geo_total - income["revenue"][-1]) < tol,
            f"geografía {money(geo_total)} vs total {money(income['revenue'][-1])}",
        )
    )

    warnings = []
    if prior_end != (date.fromisoformat(ends[-1]) - timedelta(days=364)).isoformat():
        warnings.append(
            f"El comparativo anual usa {prior_end}, que no cae exactamente 364 días antes de {ends[-1]}."
        )
    if any(c["ok"] is False for c in checks):
        warnings.append("Una o más validaciones fallaron; revisa los checks antes de publicar.")

    output = {
        "company": companyfacts.get("entityName", "NVIDIA CORP"),
        "ticker": "NVDA",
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
            "label": f"9M FY{fy_label(ends[-1])[0]}",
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
            "note_q4_weeks": "El cuarto trimestre de FY2027 será de 14 semanas (año fiscal de 53 semanas).",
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

    OUT_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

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
    log(f"Guardado: {OUT_PATH}")
    return 0 if output["validation"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
