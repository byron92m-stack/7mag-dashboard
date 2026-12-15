# Glossary

## Periods

- **FY**: the company's latest reported fiscal year.
- **TTM**: trailing twelve months, computed as `FY + current YTD − prior-year YTD` when a newer 10-Q exists.
- **TTM window**: the periods used in that calculation (for example `FY2026 + Q1 FY2027 − Q1 FY2026`).
- **Balance date**: the closing date of the balance sheet used for net cash and enterprise value. It is the latest 10-Q when newer than the 10-K; otherwise the 10-K.

## Metrics

- **Net cash**: cash + short-term investments + marketable securities (current and non-current) − total financial debt (current, non-current and commercial paper).
- **EBITDA (TTM)**: operating income TTM + depreciation and amortization TTM.
- **FCF (TTM)**: operating cash flow TTM − capex TTM.
- **EV (TTM)**: market capitalization − net cash at the balance date.
- **EV/EBITDA (TTM)**: EV (TTM) / EBITDA (TTM).
- **FCF yield (TTM)**: FCF (TTM) / market capitalization.
- **P/E (TTM)**: price / (net income TTM / latest reported diluted shares).
- **P/E (FY)**: price / diluted EPS from the latest 10-K, shown as the secondary reference.
- **NOPAT**: operating income × (1 − 21%).
- **ROIC (comparison, gross capital)**: NOPAT TTM / (equity + total debt). Cash is not netted.
- **ROIC (EVA, net capital)**: the NVIDIA EVA model definition, using invested capital net of cash and marketable securities. It is deliberately different from the comparison definition.
- **EVA**: `NOPAT − WACC × invested capital`; the capital charge is `WACC × invested capital`.
- **DCF**: ten-year FCFF projection plus a Gordon terminal value, divided by diluted shares after adding net cash. A non-positive share count returns no per-share value.
- **Forward P/E**: current price / consensus EPS for the next unreported fiscal year. Third-party estimate, not SEC XBRL.
- **5Y median P/E**: median of fiscal-year-end split-adjusted close / diluted EPS over the last five fiscal years; non-positive years are excluded and the count used is shown.
- **YTD price return**: current price / prior calendar-year-end close − 1; excludes dividends.
- **Altman Z-Score**: `1.2 × working capital / assets + 1.4 × retained earnings / assets + 3.3 × EBIT / assets + 0.6 × equity / liabilities + 1.0 × revenue / assets`.

## Data fields

- `metric_basis`: per-metric map of `TTM` or `FY`.
- `ttm_window`: the periods used in the TTM calculation.
- `fallback_metrics`: metrics that fell back to FY because a TTM leg was missing.
- `balance_date`: the date of the balance sheet used for net cash and EV.
- `data/*_market.json`: third-party market snapshot with `forward`, `forward_pe`, `pe_history`, `pe_median_5y`, `pe_median_years_used` and `ytd`.
- `pe_ttm` / `pe_fy`, `ev_ebitda_ttm` / `ev_ebitda_fy`, `fcf_yield_ttm` / `fcf_yield_fy`: comparison payload pairs; TTM is primary and FY is the secondary reference.
