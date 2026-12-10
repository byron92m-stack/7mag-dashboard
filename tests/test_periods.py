from mag7.normalize.periods import (
    compact_quarter_label,
    fiscal_year_label,
    quarter_label,
    quarter_number,
)


def test_nvda_january_calendar() -> None:
    assert fiscal_year_label("2026-10-25", 1) == "FY2027"
    assert quarter_number("2026-10-25", 1) == 3
    assert quarter_label("2026-10-25", 1) == "Q3 FY2027"
    assert compact_quarter_label("2026-10-25", 1) == "Q3FY2027"
    assert fiscal_year_label("2026-01-25", 1) == "FY2026"


def test_apple_september_calendar() -> None:
    assert fiscal_year_label("2025-12-27", 9) == "FY2026"
    assert quarter_number("2025-12-27", 9) == 1
    assert quarter_label("2026-09-26", 9) == "Q4 FY2026"


def test_microsoft_june_calendar() -> None:
    assert fiscal_year_label("2025-09-30", 6) == "FY2026"
    assert quarter_number("2025-09-30", 6) == 1
    assert quarter_label("2026-06-30", 6) == "Q4 FY2026"


def test_alphabet_december_calendar() -> None:
    assert fiscal_year_label("2026-09-30", 12) == "FY2026"
    assert quarter_number("2026-09-30", 12) == 3
    assert quarter_label("2026-09-30", 12) == "Q3 FY2026"
    assert quarter_label("2026-03-31", 12) == "Q1 FY2026"
