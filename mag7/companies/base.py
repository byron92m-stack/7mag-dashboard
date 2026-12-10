"""Shared helpers for company XBRL adapters.

The adapters still own their tag maps and balance-sheet quirks, but the SEC
client plumbing, fiscal helpers and quarter parsing live here.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from mag7 import paths
from mag7.config import Company, get_company
from mag7.sec.client import SecClient

XBRL_NS = "{http://www.xbrl.org/2003/instance}"


class CompanyAdapter:
    """Bind one company's CIK, cache and SEC client to common helpers."""

    def __init__(
        self,
        ticker: str,
        client: SecClient | None = None,
        company: Company | None = None,
    ) -> None:
        self.company = company or get_company(ticker)
        self.ticker = self.company.ticker
        self.client = client or SecClient()
        self.raw_dir = paths.raw_dir(self.ticker)
        self.cik_int = self.company.cik_int
        self.archive_base = (
            f"https://www.sec.gov/Archives/edgar/data/{self.cik_int}"
        )

    # ------------------------------------------------------------------
    # I/O
    # ------------------------------------------------------------------
    def log(self, msg: str = "") -> None:
        print(msg, flush=True)

    def http_get_text(
        self, url: str, cache: Path, refresh: bool = False, binary: bool = False
    ):
        data = self.client.get(url, cache, refresh)
        return data if binary else data.decode("utf-8")

    def http_get_bytes(self, url: str, cache: Path, refresh: bool = False) -> bytes:
        return self.client.get(url, cache, refresh)

    def get_instance_10k(self, accession: str, label: str, refresh: bool) -> bytes:
        accn_path = accession.replace("-", "")
        base = f"{self.archive_base}/{accn_path}"
        index = json.loads(
            self.http_get_text(
                f"{base}/index.json", self.raw_dir / f"index_{label}.json", refresh
            )
        )
        files = [
            item["name"]
            for item in index.get("directory", {}).get("item", [])
            if item["name"].endswith("_htm.xml")
        ]
        if not files:
            raise SystemExit(f"10-K instance not found: {label} ({accession})")
        return self.http_get_text(
            f"{base}/{files[0]}",
            self.raw_dir / f"10k_{label}.xml",
            refresh,
            binary=True,
        )

    def get_instance_10q(self, accn: str, label: str, refresh: bool) -> bytes:
        accn_path = accn.replace("-", "")
        base = f"{self.archive_base}/{accn_path}"
        index = json.loads(
            self.http_get_text(
                f"{base}/index.json", self.raw_dir / f"index_{label}.json", refresh
            )
        )
        files = [
            item["name"]
            for item in index.get("directory", {}).get("item", [])
            if item["name"].endswith("_htm.xml")
        ]
        if not files:
            raise SystemExit(f"10-Q XBRL instance not found: {accn}")
        return self.http_get_bytes(
            f"{base}/{files[0]}", self.raw_dir / f"10q_{label}.xml", refresh
        )

    # ------------------------------------------------------------------
    # Annual metadata
    # ------------------------------------------------------------------
    def fiscal_ends(self, facts: dict) -> list[str]:
        instants: dict[str, dict] = {}
        for entry in facts.get("Assets", {}).get("units", {}).get("USD", []):
            if entry.get("form") != "10-K" or entry.get("start"):
                continue
            end = entry["end"]
            if end not in instants or entry.get("filed", "") > instants[end].get(
                "filed", ""
            ):
                instants[end] = entry
        ends = sorted(instants)
        if len(ends) < 5:
            raise SystemExit(f"Only {len(ends)} fiscal closes found; 5 are required.")
        return ends[-5:]

    def get_10k_accessions(
        self,
        submissions: dict,
        company: Company | None = None,
        raw_dir: Path | None = None,
        client: SecClient | None = None,
        refresh: bool = False,
    ) -> dict[str, str]:
        """Include the paginated submissions files (older 10-Ks)."""
        client = client or self.client
        raw_dir = raw_dir or self.raw_dir
        arrays = [submissions["filings"]["recent"]]
        for file_info in submissions["filings"].get("files", []):
            try:
                old = client.get_json(
                    f"https://data.sec.gov/submissions/{file_info['name']}",
                    raw_dir / file_info["name"],
                    refresh,
                )
                arrays.append(old)
            except (Exception, SystemExit):
                continue
        out: dict[str, str] = {}
        for arr in arrays:
            for form, report_date, accession in zip(
                arr.get("form", []),
                arr.get("reportDate", []),
                arr.get("accessionNumber", []),
            ):
                if form == "10-K":
                    out.setdefault(report_date, accession)
        return out

    def get_public_float(
        self, dei: dict, accn_by_end: dict[str, str], ends: list[str]
    ) -> list[float | None]:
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

    # ------------------------------------------------------------------
    # Quarterly facts
    # ------------------------------------------------------------------
    def days(self, start: str | None, end: str | None) -> int | None:
        if not start or not end:
            return None
        return (date.fromisoformat(end) - date.fromisoformat(start)).days

    def pick(
        self,
        facts: dict,
        tags: list[str],
        end: str,
        duration: bool,
        unit: str = "USD",
        days: tuple[int, int] = (80, 100),
    ) -> tuple[float | None, str | None]:
        for tag in tags:
            node = facts.get(tag, {}).get("units", {}).get(unit, [])
            candidates = [x for x in node if x.get("end") == end]
            if duration:
                candidates = [
                    x
                    for x in candidates
                    if x.get("start")
                    and days[0] <= (self.days(x.get("start"), x.get("end")) or 0) <= days[1]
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
        self,
        facts: dict,
        tags: list[str],
        ends: list[str],
        duration: bool,
        unit: str = "USD",
        days: tuple[int, int] = (80, 100),
    ) -> list[float | None]:
        return [
            self.pick(facts, tags, end, duration, unit, days)[0] for end in ends
        ]

    @staticmethod
    def derive(total, *parts):
        if total is None or any(p is None for p in parts):
            return None
        return total - sum(parts)

    @staticmethod
    def parse_instance(xml_bytes: bytes) -> list[dict]:
        root = ET.fromstring(xml_bytes)
        contexts: dict[str, dict] = {}
        for ctx in root.findall(XBRL_NS + "context"):
            period = ctx.find(XBRL_NS + "period")
            if period is None:
                continue
            start = period.findtext(XBRL_NS + "startDate")
            end = period.findtext(XBRL_NS + "endDate") or period.findtext(
                XBRL_NS + "instant"
            )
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

    def find_start(self, facts: list[dict], end: str, days: tuple[int, int]) -> str:
        for fact in facts:
            if (
                fact["tag"]
                not in ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
                or fact["end"] != end
                or fact["dims"]
                or not fact["start"]
            ):
                continue
            if days[0] <= (self.days(fact["start"], end) or 0) <= days[1]:
                return fact["start"]
        raise SystemExit(f"Period start not found: {end} in the 10-Q instance")

    def find_ytd_start(self, facts: list[dict], end: str) -> str:
        """YTD start for a 10-Q: 9M, 6M or 3M (e.g. Microsoft may file Q1)."""
        for window in ((260, 290), (170, 200), (80, 100)):
            try:
                return self.find_start(facts, end, window)
            except SystemExit:
                continue
        raise SystemExit(f"No YTD period found for {end}")

    @staticmethod
    def money(value: float | None) -> str:
        return "—" if value is None else f"{value / 1e9:,.1f} B"

    @staticmethod
    def check(
        name: str, ok: bool, detail: str, independent: bool = True
    ) -> dict:
        return {
            "name": name,
            "ok": bool(ok),
            "detail": detail,
            "independent": independent,
        }

    @staticmethod
    def check_plain(
        name: str, ok: bool, detail: str, independent: bool = True
    ) -> dict:
        item = {"name": name, "ok": bool(ok), "detail": detail}
        if not independent:
            item["independent"] = False
        return item
