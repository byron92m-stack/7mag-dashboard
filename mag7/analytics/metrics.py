"""Pure formatting and ratio helpers shared by renderers."""

from __future__ import annotations


def safe_div(a, b):
    return None if a is None or b in (None, 0) else a / b


def safe_sub(a, b):
    return None if a is None or b is None else a - b


def safe_add(a, b):
    return None if a is None or b is None else a + b


def pct(a, b):
    r = safe_div(a, b)
    return None if r is None else r * 100


def yoy(series: list[float | None]) -> list[float | None]:
    out: list[float | None] = [None]
    for i in range(1, len(series)):
        out.append(pct(safe_sub(series[i], series[i - 1]), series[i - 1]))
    return out


def cagr(series: list[float | None]) -> float | None:
    if len(series) < 2 or not series[0] or series[-1] is None or series[0] <= 0:
        return None
    return ((series[-1] / series[0]) ** (1 / (len(series) - 1)) - 1) * 100


def fmt_m(v, paren: bool = False, dec: int = 0) -> str:
    if v is None:
        return "—"
    s = f"{abs(v) / 1e6:,.{dec}f}"
    return f"({s})" if v < 0 or (paren and v != 0) else s


def fmt_pct(v, dec: int = 1) -> str:
    return "—" if v is None else f"{v:,.{dec}f}%"


def fmt_signed(v, dec: int = 1, suffix: str = "") -> str:
    return "—" if v is None else f"{v:+.{dec}f}{suffix}"


def fmt_x(v, dec: int = 2) -> str:
    return "—" if v is None else f"{v:,.{dec}f}x"


def fmt_days(v, dec: int = 1) -> str:
    return "—" if v is None else f"{v:,.{dec}f}"


def fmt_num(v, dec: int = 2) -> str:
    return "—" if v is None else f"{v:,.{dec}f}"


def fmt_eps(v) -> str:
    return "—" if v is None else f"{v:,.2f}"


def fmt_b(v) -> str:
    if v is None:
        return "—"
    sign = "-" if v < 0 else ""
    value = abs(v)
    if value >= 1e12:
        return f"{sign}${value / 1e12:,.2f}T"
    return f"{sign}${value / 1e9:,.1f}B"


def fmt_price(v) -> str:
    return "—" if v is None else f"${v:,.2f}"
