# ADR 0002 — TTM primary, FY secondary

## Status

Accepted.

## Context

Company dashboards and the Mag7 comparison displayed the same metric names with different windows:
some were FY and some TTM. That made cross-dashboard comparisons ambiguous.

## Decision

For valuation metrics, TTM is the primary basis and FY is the secondary reference:

- `P/E (TTM)` primary; `P/E (FY)` secondary.
- `EV/EBITDA (TTM)` primary; FY reference in the detail row/delta.
- `FCF yield (TTM)` primary; FY reference in the detail row/delta.

TTM is `FY + current YTD − prior-year YTD` only when the latest 10-Q is newer than the 10-K. If any
leg is missing, the metric falls back to FY and the UI labels it as such.

Balance-sheet inputs use the latest reported balance: the 10-Q when newer than the 10-K, otherwise
the 10-K. The balance date is shown next to the metric.

## Consequences

- The comparison and company dashboards share one metric implementation.
- HTML labels change intentionally and the golden hash manifest must be updated.
- Summing four quarters is not used; the dataset does not store a complete quarterly series.
