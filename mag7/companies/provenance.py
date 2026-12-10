"""Filing metadata for normalized annual periods."""

from __future__ import annotations


def annual_filings(gaap: dict, ends: list[str]) -> dict[str, dict]:
    """Return accession/filed metadata for each fiscal-year end.

    The SEC companyfacts payload repeats the same period across many tags and
    filings (including comparatives in later 10-Ks). We pick the earliest 10-K
    that reported each period end, which is the original filing for that year.
    """
    wanted = set(ends)
    best: dict[str, dict] = {}
    for tag in (
        "Assets",
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "NetIncomeLoss",
    ):
        node = gaap.get(tag) or {}
        for facts in (node.get("units") or {}).values():
            for fact in facts:
                end = fact.get("end")
                if fact.get("form") != "10-K" or end not in wanted:
                    continue
                current = best.get(end)
                if current is None or fact.get("filed", "") < current.get("filed", ""):
                    best[end] = fact
        if best:
            break
    return {
        end: {
            "form": fact.get("form"),
            "filed": fact.get("filed"),
            "accn": fact.get("accn"),
            "fy": fact.get("fy"),
            "fp": fact.get("fp"),
        }
        for end, fact in sorted(best.items())
    }
