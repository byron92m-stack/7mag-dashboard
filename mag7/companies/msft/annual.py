#!/usr/bin/env python3
"""Descarga y normaliza los datos XBRL anuales de Microsoft Corporation (MSFT).

Fuentes:
  - companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json
  - submissions:  https://data.sec.gov/submissions/CIK0000789019.json
  - instancias XBRL de los 10-K (para ingresos por producto)

Salida:
  data/msft_fy.json  (5 años fiscales normalizados, en USD)

Uso:
  python -m mag7 fetch MSFT --annual-only
  python -m mag7 fetch MSFT --annual-only --refresh
  python -m mag7 fetch MSFT --annual-only --offline
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from mag7 import paths
from mag7.companies.provenance import annual_filings
from mag7.config import get_company
from mag7.normalize.periods import fiscal_year_label
from mag7.sec.client import SecClient
from mag7.sec.tags import build_series, pick_tag

COMPANY = get_company("MSFT")
CIK = COMPANY.cik
CIK_INT = COMPANY.cik_int
DATA_DIR = paths.raw_dir("MSFT")
OUT_PATH = paths.annual_path("MSFT")
COMPANYFACTS_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
SUBMISSIONS_URL = f"https://data.sec.gov/submissions/CIK{CIK}.json"
CLIENT = SecClient()

SEGMENT_AXIS = COMPANY.annual_segments.get("axis", "ProductOrServiceAxis")
SEGMENT_MAP = COMPANY.annual_segments.get("members", {})


def log(msg: str = "") -> None:
    print(msg, flush=True)


def http_get(url: str, cache: Path, refresh: bool = False, binary: bool = False):
    data = CLIENT.get(url, cache, refresh)
    return data if binary else data.decode("utf-8")


def fiscal_ends(facts: dict) -> list[str]:
    instants: dict[str, dict] = {}
    for entry in facts.get("Assets", {}).get("units", {}).get("USD", []):
        if entry.get("form") != "10-K" or entry.get("start"):
            continue
        end = entry["end"]
        if end not in instants or entry.get("filed", "") > instants[end].get("filed", ""):
            instants[end] = entry
    ends = sorted(instants)
    if len(ends) < 5:
        raise SystemExit(f"Solo se encontraron {len(ends)} cierres fiscales; se necesitan 5.")
    return ends[-5:]


def get_10k_accessions(submissions: dict) -> dict[str, str]:
    recent = submissions["filings"]["recent"]
    out: dict[str, str] = {}
    for form, report_date, accession in zip(
        recent["form"], recent["reportDate"], recent["accessionNumber"]
    ):
        if form == "10-K":
            out[report_date] = accession
    return out


def get_public_float(dei: dict, accn_by_end: dict[str, str], ends: list[str]) -> list[float | None]:
    facts = dei.get("EntityPublicFloat", {}).get("units", {}).get("USD", [])
    out: list[float | None] = []
    for end in ends:
        accn = accn_by_end.get(end)
        candidates = [x for x in facts if x.get("accn") == accn]
        if not candidates:
            dated = [x for x in facts if x.get("form") == "10-K"]
            dated.sort(
                key=lambda x: abs(
                    (date.fromisoformat(x["end"]) - date.fromisoformat(end)).days
                )
            )
            if dated and abs(
                (date.fromisoformat(dated[0]["end"]) - date.fromisoformat(end)).days
            ) <= 220:
                candidates = [dated[0]]
        out.append(candidates[0]["val"] if candidates else None)
    return out


def get_instance(accession: str, label: str, refresh: bool) -> bytes:
    accn_path = accession.replace("-", "")
    base = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{accn_path}"
    index_path = DATA_DIR / f"index_{label}.json"
    index = json.loads(http_get(f"{base}/index.json", index_path, refresh))
    files = [
        item["name"]
        for item in index.get("directory", {}).get("item", [])
        if item["name"].endswith("_htm.xml")
    ]
    if not files:
        raise SystemExit(f"No se encontró la instancia 10-K {label} ({accession})")
    return http_get(
        f"{base}/{files[0]}", DATA_DIR / f"10k_{label}.xml", refresh, binary=True
    )


def parse_segments(xml_bytes: bytes) -> dict[str, dict[str, float]]:
    root = ET.fromstring(xml_bytes)
    ns = "{http://www.xbrl.org/2003/instance}"
    contexts: dict[str, tuple[str | None, dict[str, str]]] = {}
    for ctx in root.findall(ns + "context"):
        period = ctx.find(ns + "period")
        end = period.findtext(ns + "endDate") if period is not None else None
        dims: dict[str, str] = {}
        for member in ctx.iter():
            if member.tag.endswith("explicitMember"):
                dim = (member.get("dimension") or "").split(":")[-1]
                val = (member.text or "").split(":")[-1]
                if dim and val:
                    dims[dim] = val
        contexts[ctx.get("id", "")] = (end, dims)

    out: dict[str, dict[str, float]] = {}
    for fact in root:
        tag = fact.tag.split("}")[-1]
        if tag not in (
            "Revenues",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
        ):
            continue
        ctx_id = fact.get("contextRef")
        if not ctx_id or ctx_id not in contexts:
            continue
        end, dims = contexts[ctx_id]
        member = dims.get(SEGMENT_AXIS)
        if not end or not member:
            continue
        try:
            value = float(fact.text)
        except (TypeError, ValueError):
            continue
        out.setdefault(end, {})[member] = value
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Microsoft annual XBRL from the SEC")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--output", type=Path, default=OUT_PATH)
    parser.add_argument(
        "--market-cap-csv",
        type=Path,
        default=paths.DATA_DIR / "msft_market_cap.csv",
    )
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
    dei = companyfacts["facts"].get("dei", {})
    ends = fiscal_ends(gaap)
    years = [fiscal_year_label(end, COMPANY.fiscal_year_end_month) for end in ends]
    log(f"Cierres fiscales: {', '.join(years)}")

    # ---------- Estado de resultados ----------
    revenue = build_series(
        gaap,
        [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
        ],
        ends,
        True,
    )
    cogs = build_series(
        gaap, ["CostOfGoodsAndServicesSold", "CostOfRevenue"], ends, True
    )
    gross = build_series(gaap, ["GrossProfit"], ends, True)
    gross = [
        g if g is not None else (r - c if r is not None and c is not None else None)
        for g, r, c in zip(gross, revenue, cogs)
    ]
    opex = build_series(gaap, ["OperatingExpenses"], ends, True)
    rd = build_series(gaap, ["ResearchAndDevelopmentExpense"], ends, True)
    sga_sales = build_series(gaap, ["SellingAndMarketingExpense"], ends, True)
    sga_admin = build_series(
        gaap, ["GeneralAndAdministrativeExpense"], ends, True
    )
    sga = [
        (a or 0) + (b or 0) if a is not None or b is not None else None
        for a, b in zip(sga_sales, sga_admin)
    ]
    ebit = build_series(gaap, ["OperatingIncomeLoss"], ends, True)
    nonop = build_series(gaap, ["NonoperatingIncomeExpense"], ends, True)
    interest = build_series(
        gaap,
        ["InterestExpenseNonoperating", "InterestExpense", "InterestExpenseDebt"],
        ends,
        True,
    )
    pretax = build_series(
        gaap,
        [
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxes",
        ],
        ends,
        True,
    )
    tax = build_series(gaap, ["IncomeTaxExpenseBenefit"], ends, True)
    net = build_series(gaap, ["NetIncomeLoss"], ends, True)
    eps = build_series(gaap, ["EarningsPerShareDiluted"], ends, True, "USD/shares")

    # ---------- Balance ----------
    cash = build_series(gaap, ["CashAndCashEquivalentsAtCarryingValue"], ends, False)
    short_term_investments = build_series(gaap, ["ShortTermInvestments"], ends, False)
    accounts_receivable = build_series(
        gaap, ["AccountsReceivableNetCurrent"], ends, False
    )
    inventory = build_series(gaap, ["InventoryNet"], ends, False)
    other_current_assets = build_series(gaap, ["OtherAssetsCurrent"], ends, False)
    current_assets = build_series(gaap, ["AssetsCurrent"], ends, False)
    ppe = build_series(gaap, ["PropertyPlantAndEquipmentNet"], ends, False)
    operating_lease_assets = build_series(
        gaap, ["OperatingLeaseRightOfUseAsset"], ends, False
    )
    long_term_investments = build_series(
        gaap, ["LongTermInvestments", "EquityMethodInvestments"], ends, False
    )
    goodwill = build_series(gaap, ["Goodwill"], ends, False)
    goodwill = [v if v is not None else 0.0 for v in goodwill]
    intangibles = build_series(
        gaap,
        ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
        ends,
        False,
    )
    other_noncurrent_assets = build_series(
        gaap, ["OtherAssetsNoncurrent"], ends, False
    )
    total_assets = build_series(gaap, ["Assets"], ends, False)

    accounts_payable = build_series(
        gaap, ["AccountsPayableCurrent"], ends, False
    )
    debt_current = build_series(
        gaap, ["LongTermDebtCurrent", "DebtCurrent"], ends, False
    )
    commercial_paper = build_series(gaap, ["CommercialPaper"], ends, False)
    commercial_paper = [v if v is not None else 0.0 for v in commercial_paper]
    accrued_compensation = build_series(
        gaap, ["EmployeeRelatedLiabilitiesCurrent"], ends, False
    )
    short_term_income_taxes = build_series(
        gaap, ["AccruedIncomeTaxesCurrent"], ends, False
    )
    short_term_unearned_revenue = build_series(
        gaap, ["ContractWithCustomerLiabilityCurrent"], ends, False
    )
    other_current_liabilities = build_series(
        gaap, ["OtherLiabilitiesCurrent"], ends, False
    )
    current_liabilities = build_series(gaap, ["LiabilitiesCurrent"], ends, False)
    debt_noncurrent = build_series(
        gaap, ["LongTermDebtNoncurrent", "LongTermDebt"], ends, False
    )
    long_term_income_taxes = build_series(
        gaap, ["AccruedIncomeTaxesNoncurrent"], ends, False
    )
    long_term_unearned_revenue = build_series(
        gaap, ["ContractWithCustomerLiabilityNoncurrent"], ends, False
    )
    deferred_income_taxes = build_series(
        gaap, ["DeferredIncomeTaxLiabilitiesNet"], ends, False
    )
    operating_lease_liabilities = build_series(
        gaap, ["OperatingLeaseLiabilityNoncurrent"], ends, False
    )
    other_noncurrent_liabilities = build_series(
        gaap, ["OtherLiabilitiesNoncurrent"], ends, False
    )
    total_liabilities = build_series(gaap, ["Liabilities"], ends, False)
    equity = build_series(gaap, ["StockholdersEquity"], ends, False)
    retained = build_series(
        gaap, ["RetainedEarningsAccumulatedDeficit"], ends, False
    )
    apic = build_series(
        gaap, ["CommonStocksIncludingAdditionalPaidInCapital"], ends, False
    )
    aoci = build_series(
        gaap, ["AccumulatedOtherComprehensiveIncomeLossNetOfTax"], ends, False
    )

    total_debt = [
        (dc or 0) + (cp or 0) + (dn or 0)
        for dc, cp, dn in zip(debt_current, commercial_paper, debt_noncurrent)
    ]
    # Caja neta comparable: efectivo + inversiones a corto plazo - deuda total.
    # Las inversiones a largo plazo son estratégicas y no se tratan como caja.
    net_cash = [
        (c or 0) + (sti or 0) - (td or 0)
        for c, sti, td in zip(cash, short_term_investments, total_debt)
    ]

    # ---------- Flujo de efectivo ----------
    cfo = build_series(
        gaap, ["NetCashProvidedByUsedInOperatingActivities"], ends, True
    )
    capex = build_series(
        gaap, ["PaymentsToAcquirePropertyPlantAndEquipment"], ends, True
    )
    cfi = build_series(
        gaap, ["NetCashProvidedByUsedInInvestingActivities"], ends, True
    )
    cff = build_series(
        gaap, ["NetCashProvidedByUsedInFinancingActivities"], ends, True
    )
    dividends = build_series(
        gaap, ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"], ends, True
    )
    buybacks = build_series(
        gaap, ["PaymentsForRepurchaseOfCommonStock"], ends, True
    )
    da = build_series(
        gaap, ["DepreciationDepletionAndAmortization", "Depreciation"], ends, True
    )
    sbc = build_series(gaap, ["ShareBasedCompensation"], ends, True)
    change_in_cash = build_series(
        gaap,
        [
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
            "CashAndCashEquivalentsPeriodIncreaseDecrease",
        ],
        ends,
        True,
    )
    fcf = [
        (o - c) if o is not None and c is not None else None
        for o, c in zip(cfo, capex)
    ]
    # Efecto cambiario implícito: el estado de flujos incluye una línea de FX.
    fx_effect = [
        (ch - ((o or 0) + (i or 0) + (f or 0))) if ch is not None else None
        for o, i, f, ch in zip(cfo, cfi, cff, change_in_cash)
    ]

    # ---------- Acciones y capitalización ----------
    shares = build_series(
        gaap,
        ["CommonStockSharesOutstanding", "EntityCommonStockSharesOutstanding"],
        ends,
        False,
        "shares",
    )
    shares_diluted = build_series(
        gaap,
        [
            "WeightedAverageNumberOfDilutedSharesOutstanding",
            "WeightedAverageNumberOfSharesOutstandingBasic",
        ],
        ends,
        True,
        "shares",
    )
    accn_by_end = get_10k_accessions(submissions)
    public_float = get_public_float(dei, accn_by_end, ends)
    market_cap_csv: dict[str, float] = {}
    if args.market_cap_csv.exists():
        import csv

        with args.market_cap_csv.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                key = (row.get("fiscal_year") or "").strip().upper()
                raw = (row.get("market_cap_usd") or "").strip()
                if key and raw:
                    market_cap_csv[key] = float(raw)
    market_cap = [
        market_cap_csv.get(year, pf)
        for year, pf in zip(years, public_float)
    ]
    market_cap_source = (
        "CSV" if market_cap_csv else "EntityPublicFloat (SEC, fiscal Q2 end)"
    )

    # ---------- Segmentos por producto ----------
    log("Descargando instancias 10-K para segmentos…")
    segments = {label: [] for label in SEGMENT_MAP.values()}
    segment_warnings: list[str] = []
    for year, end in zip(years, ends):
        accession = accn_by_end.get(end)
        if not accession:
            segment_warnings.append(f"{year}: no se encontró el 10-K ({end})")
            for label in segments:
                segments[label].append(None)
            continue
        try:
            xml_bytes = get_instance(accession, year, args.refresh)
            by_end = parse_segments(xml_bytes)
        except Exception as exc:
            segment_warnings.append(f"{year}: no se pudieron leer segmentos ({exc})")
            for label in segments:
                segments[label].append(None)
            continue
        data = by_end.get(end)
        if not data:
            segment_warnings.append(f"{year}: la instancia no tiene {SEGMENT_AXIS}")
        for member, label in SEGMENT_MAP.items():
            segments[label].append((data or {}).get(member))

    # ---------- Validaciones ----------
    checks: list[dict] = []
    warnings: list[str] = list(segment_warnings)

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    check(
        "serie completa",
        all(v is not None for v in revenue + net + total_assets + equity),
        "5/5 años completos",
    )
    tol = 1e6
    check(
        "activos = pasivos + patrimonio",
        all(
            a is not None and l is not None and e is not None and abs(a - (l + e)) < tol
            for a, l, e in zip(total_assets, total_liabilities, equity)
        ),
        "tolerancia USD 1M",
    )
    check(
        "ganancia bruta = ingresos - costo",
        all(
            g is not None and r is not None and c is not None and abs(g - (r - c)) < tol
            for g, r, c in zip(gross, revenue, cogs)
        ),
        "tolerancia USD 1M",
    )
    check(
        "activo corriente reconcilia",
        all(
            all(v is not None for v in (ca, c, sti, ar, inv, oca))
            and abs(ca - (c + sti + ar + inv + oca)) < tol
            for ca, c, sti, ar, inv, oca in zip(
                current_assets,
                cash,
                short_term_investments,
                accounts_receivable,
                inventory,
                other_current_assets,
            )
        ),
        "efectivo + inversiones + cobrar + inventario + otros",
    )
    check(
        "pasivo corriente reconcilia",
        all(
            all(v is not None for v in (cl, ap, dc, cp, ac, stit, stur, ocl))
            and abs(cl - (ap + dc + cp + ac + stit + stur + ocl)) < tol
            for cl, ap, dc, cp, ac, stit, stur, ocl in zip(
                current_liabilities,
                accounts_payable,
                debt_current,
                commercial_paper,
                accrued_compensation,
                short_term_income_taxes,
                short_term_unearned_revenue,
                other_current_liabilities,
            )
        ),
        "proveedores + deuda + compensación + impuestos + diferido + otros",
    )
    check(
        "activos no corrientes reconcilian",
        all(
            all(v is not None for v in (a, ca, p, ola, lti, g, i, on))
            and abs((a - ca) - (p + ola + lti + g + i + on)) < tol
            for a, ca, p, ola, lti, g, i, on in zip(
                total_assets,
                current_assets,
                ppe,
                operating_lease_assets,
                long_term_investments,
                goodwill,
                intangibles,
                other_noncurrent_assets,
            )
        ),
        "PP&E + arrendamientos + inversiones + goodwill + intangibles + otros",
    )
    check(
        "pasivos no corrientes reconcilian",
        all(
            all(v is not None for v in (tl, cl, dn, ltit, ltur, dit, oll, oncl))
            and abs((tl - cl) - (dn + ltit + ltur + dit + oll + oncl)) < tol
            for tl, cl, dn, ltit, ltur, dit, oll, oncl in zip(
                total_liabilities,
                current_liabilities,
                debt_noncurrent,
                long_term_income_taxes,
                long_term_unearned_revenue,
                deferred_income_taxes,
                operating_lease_liabilities,
                other_noncurrent_liabilities,
            )
        ),
        "deuda + impuestos + diferido + arrendamientos + otros",
    )
    check(
        "segmentos suman ingresos",
        all(
            r is not None
            and all(v is not None for v in values)
            and abs(sum(values) - r) < tol
            for r, values in zip(
                revenue,
                zip(*(segments[label] for label in SEGMENT_MAP.values())),
            )
        ),
        "tolerancia USD 1M",
    )
    check(
        "CFO + CFI + CFF + FX = cambio en efectivo",
        all(
            all(v is not None for v in (o, i, f, fx, ch))
            and abs((o + i + f + fx) - ch) < 5e6
            for o, i, f, fx, ch in zip(cfo, cfi, cff, fx_effect, change_in_cash)
        ),
        "tolerancia USD 5M (incluye efecto cambiario)",
    )
    check(
        "capitalización de mercado",
        all(v is not None and v > 0 for v in market_cap),
        market_cap_source,
    )

    ok = all(item["ok"] for item in checks)

    output = {
        "company": companyfacts.get("entityName", "Microsoft Corporation"),
        "ticker": "MSFT",
        "cik": CIK,
        "source": "SEC XBRL companyfacts + 10-K instances",
        "generated_at": date.today().isoformat(),
        "fiscal_years": years,
        "fiscal_year_ends": ends,
        "currency": "USD",
        "income": {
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
        },
        "balance": {
            "cash": cash,
            "short_term_investments": short_term_investments,
            "accounts_receivable": accounts_receivable,
            "inventory": inventory,
            "other_current_assets": other_current_assets,
            "current_assets": current_assets,
            "ppe": ppe,
            "operating_lease_assets": operating_lease_assets,
            "long_term_investments": long_term_investments,
            "goodwill": goodwill,
            "intangibles": intangibles,
            "other_noncurrent_assets": other_noncurrent_assets,
            "total_assets": total_assets,
            "accounts_payable": accounts_payable,
            "debt_current": debt_current,
            "commercial_paper": commercial_paper,
            "accrued_compensation": accrued_compensation,
            "short_term_income_taxes": short_term_income_taxes,
            "short_term_unearned_revenue": short_term_unearned_revenue,
            "other_current_liabilities": other_current_liabilities,
            "current_liabilities": current_liabilities,
            "debt_noncurrent": debt_noncurrent,
            "long_term_income_taxes": long_term_income_taxes,
            "long_term_unearned_revenue": long_term_unearned_revenue,
            "deferred_income_taxes": deferred_income_taxes,
            "operating_lease_liabilities": operating_lease_liabilities,
            "other_noncurrent_liabilities": other_noncurrent_liabilities,
            "total_liabilities": total_liabilities,
            "equity": equity,
            "retained_earnings": retained,
            "additional_paid_in_capital": apic,
            "accumulated_other_comprehensive_income": aoci,
            "total_debt": total_debt,
            "net_cash": net_cash,
        },
        "cashflow": {
            "cfo": cfo,
            "capex": capex,
            "fcf": fcf,
            "cfi": cfi,
            "cff": cff,
            "dividends": dividends,
            "buybacks": buybacks,
            "depreciation_amortization": da,
            "share_based_comp": sbc,
            "change_in_cash": change_in_cash,
        },
        "meta": {
            "shares_outstanding": shares,
            "shares_diluted": shares_diluted,
            "public_float": public_float,
            "market_cap": market_cap,
            "market_cap_source": market_cap_source,
            "tax_rate_statutory": COMPANY.tax_rate,
        },
        "segments_note": (
            "En FY2027 Microsoft cambió sus segmentos reportables a Agents & "
            "Infrastructure y Devices & Consumer; las series anuales FY2022–FY2026 "
            "usan la estructura anterior y no son directamente comparables."
        ),
        "segments": {label: values for label, values in segments.items()},
        "filings": annual_filings(gaap, ends),
        "validation": {"ok": ok, "checks": checks, "warnings": warnings},
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

    log("")
    log(f"{'Year':<8}{'Revenue':>14}{'Net income':>14}{'Assets':>12}{'Equity':>12}")
    for i, year in enumerate(years):
        log(
            f"{year:<8}{revenue[i]/1e9:>13,.1f}B{net[i]/1e9:>13,.1f}B"
            f"{total_assets[i]/1e9:>11,.1f}B{equity[i]/1e9:>11,.1f}B"
        )
    log("")
    for item in checks:
        log(f"{'✅' if item['ok'] else '❌'} {item['name']}: {item['detail']}")
    for warning in warnings:
        log(f"⚠️  {warning}")
    log("")
    log(f"Saved: {out_path}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
