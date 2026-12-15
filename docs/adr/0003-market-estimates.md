# ADR 0003 — Separate third-party market estimates

## Status

Accepted.

## Context

The dashboards are built from SEC XBRL and a committed Nasdaq price snapshot. Readers also want
Forward P/E, historical P/E medians and YTD returns. These require third-party data: consensus EPS
estimates and historical prices. They are not available from SEC filings, and mixing them with
reported TTM/FY metrics would blur provenance.

## Decision

- Keep third-party market metrics in a separate committed snapshot, `data/{ticker}_market.json`.
- Fetch forward EPS from the Nasdaq analyst earnings forecast and historical split-adjusted closes
  from the Nasdaq historical endpoint.
- Compute Forward P/E as current price / consensus EPS for the next unreported fiscal year (first
  forecast year after the latest 10-K fiscal year end).
- Compute the historical P/E median from the last five fiscal years, using fiscal-year-end
  split-adjusted closes and diluted EPS; exclude non-positive years and show the count used.
- Compute YTD as a price return from the prior calendar-year-end close; dividends are not included.
- Render the metrics in a separate “Market estimates (third-party)” section with source and as-of
  labels. They do not enter the SEC-reported TTM/FY tables or the DCF.
- Refresh the snapshot with `python -m mag7 market TICKER` / `make market`. The SEC refresh
  workflow refreshes it alongside filings.

## Consequences

- The project now has two provenance classes: SEC-reported and third-party market data.
- Forward estimates can diverge across providers and are not audited like SEC data.
- The 5Y window is limited by the five annual fiscal years currently normalized; a 10Y median would
  require extending the annual history.
- Golden HTML hashes change when the new section is rendered; the market snapshot is committed so
  builds remain offline and reproducible.
