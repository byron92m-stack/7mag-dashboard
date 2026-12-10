"""Helpers to select XBRL facts from SEC ``companyfacts`` payloads."""

from __future__ import annotations

from datetime import date


def days(start: str | None, end: str | None) -> int | None:
    if not start or not end:
        return None
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def annual_entries(
    facts: dict,
    tag: str,
    unit: str = "USD",
) -> list[dict]:
    """Facts reported in a 10-K for a full fiscal year."""
    node = facts.get(tag)
    if not node:
        return []
    return [
        entry
        for entry in node.get("units", {}).get(unit, [])
        if entry.get("form") == "10-K" and entry.get("fp") == "FY"
    ]


def pick(
    entries: list[dict],
    end: str,
    duration: bool,
    min_days: int = 350,
    max_days: int = 380,
) -> float | None:
    candidates = [entry for entry in entries if entry.get("end") == end]
    if duration:
        candidates = [
            entry
            for entry in candidates
            if entry.get("start")
            and min_days <= (days(entry.get("start"), entry.get("end")) or 0) <= max_days
        ]
    else:
        candidates = [entry for entry in candidates if not entry.get("start")]
    if not candidates:
        return None
    chosen = max(
        candidates,
        key=lambda entry: (entry.get("filed", ""), entry.get("accn", "")),
    )
    return chosen.get("val")


def pick_tag(
    facts: dict,
    tags: list[str],
    end: str,
    duration: bool,
    unit: str = "USD",
    min_days: int = 350,
    max_days: int = 380,
) -> tuple[float | None, str | None]:
    for tag in tags:
        value = pick(
            annual_entries(facts, tag, unit),
            end,
            duration,
            min_days=min_days,
            max_days=max_days,
        )
        if value is not None:
            return value, tag
    return None, None


def build_series(
    facts: dict,
    tags: list[str],
    ends: list[str],
    duration: bool,
    unit: str = "USD",
) -> list[float | None]:
    return [
        pick_tag(facts, tags, end, duration, unit)[0]
        for end in ends
    ]


def pick_period(
    facts: dict,
    tags: list[str],
    end: str,
    duration: bool,
    unit: str = "USD",
    min_days: int = 80,
    max_days: int = 100,
) -> tuple[float | None, str | None]:
    """Pick a period fact (quarter, YTD or instant) from companyfacts."""
    for tag in tags:
        node = facts.get(tag, {}).get("units", {}).get(unit, [])
        candidates = [entry for entry in node if entry.get("end") == end]
        if duration:
            candidates = [
                entry
                for entry in candidates
                if entry.get("start")
                and min_days <= (days(entry.get("start"), entry.get("end")) or 0) <= max_days
            ]
        else:
            candidates = [entry for entry in candidates if not entry.get("start")]
        if candidates:
            chosen = max(
                candidates,
                key=lambda entry: (entry.get("filed", ""), entry.get("accn", "")),
            )
            return chosen.get("val"), tag
    return None, None


def period_series(
    facts: dict,
    tags: list[str],
    ends: list[str],
    duration: bool,
    unit: str = "USD",
    min_days: int = 80,
    max_days: int = 100,
) -> list[float | None]:
    return [
        pick_period(facts, tags, end, duration, unit, min_days, max_days)[0]
        for end in ends
    ]


def derive(total, *parts):
    if total is None or any(part is None for part in parts):
        return None
    return total - sum(parts)
