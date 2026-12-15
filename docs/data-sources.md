# Data sources

SEC endpoints, fiscal calendars, provenance and optional market-cap overrides. Back to [README](../README.md).

## Data sources

- **Consolidated financials:** [SEC XBRL companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001045810.json)
  for CIK `0001045810` (NVIDIA CORP).
- **Latest quarter:** the Q3 FY2027 10-Q filed on 2026-12-09 (accession
  `0001045810-26-000101`, period ended 2026-10-25). The quarterly script also derives Q2 and Q3
  cash flow from the 6M and 9M year-to-date figures, because 10-Qs report cash flow cumulatively.
  The comparison payload exposes the prior-year 10-Q accession and filing date through
  `filings.prior_year_10q` (sourced from `prior_year_q3`).
- **Segment revenue (annual):** XBRL instances of NVIDIA's 10-K filings, using the
  `ProductOrServiceAxis` dimension (`DataCenterMember`, `GamingMember`,
  `ProfessionalVisualizationMember`, `AutomotiveMember`, `OEMAndOtherMember`).
- **Segment revenue (Q3 FY2027):** XBRL instance of the latest 10-Q. In FY2027 NVIDIA changed its
  presentation: reportable segments are `ComputeAndNetworkingSegmentMember` and
  `GraphicsSegmentMember`; revenue by market is `DataCenterMember` (sum of `HyperscaleMember` and
  `AICloudsIndustrialEnterpriseMember`) plus `EdgeComputingMember`.
- **Market capitalization:** `dei:EntityPublicFloat` from the SEC by default. This is the market
  value of the public float at the end of the **second fiscal quarter**, not at fiscal year-end.
  For a company with marginal debt like NVIDIA, the effect on WACC is negligible (D/V below 1%).
  If the accession match is unavailable, the script falls back to the 10-K public-float fact
  nearest to the fiscal year-end (within 220 days). An optional CSV can override it with exact
  market capitalization (see below).
- **Market price:** Nasdaq quote API (official close), saved to `data/nvda_price.csv` by
  `fetch_nvda_price.py`. The dashboard reads the committed CSV, so the HTML build stays offline and
  reproducible. The current snapshot uses the **2026-12-09 close of $132.91**.
- **Apple (AAPL):** companyfacts CIK `0000320193`; FY2026 10-K filed 2026-11-03 (period ended
  2026-09-26); latest 10-Qs are Q1–Q3 FY2026. Product revenue uses `ProductOrServiceAxis`
  (`IPhoneMember`, `MacMember`, `IPadMember`, `WearablesHomeandAccessoriesMember`, `ServiceMember`);
  geographic revenue uses `StatementBusinessSegmentsAxis` (Americas, Europe, Greater China, Japan,
  Rest of Asia Pacific). Price snapshot: `data/aapl_price.csv`.
- **Microsoft (MSFT):** companyfacts CIK `0000789019`; FY2026 10-K filed 2026-07-29 (period ended
  2026-06-30); latest 10-Q is Q1 FY2027 (period ended 2026-09-30). Annual segments use the old
  three reportable segments; the Q1 FY2027 10-Q uses the new **Agents & Infrastructure** and
  **Devices & Consumer** segments. Q4 FY2026 cash flow and income are derived as
  `FY2026 − (Q1+Q2+Q3)`. Price snapshot: `data/msft_price.csv`.
- **Alphabet (GOOGL):** companyfacts CIK `0001652044`; latest 10-K is FY2025 (period ended
  2025-12-31); latest 10-Qs are Q1–Q3 FY2026. Segments use `StatementBusinessSegmentsAxis`
  (Google Services, Google Cloud, Other Bets); geography uses `StatementGeographicalAxis`
  (US, EMEA, Asia Pacific, Americas ex-US); product lines use `ProductOrServiceAxis`
  (Search, YouTube, Network, subscriptions), which do not sum the total because Cloud and
  Other Bets are outside Google Services. Price snapshot: `data/googl_price.csv`.
- **Amazon (AMZN):** companyfacts CIK `0001018724`; latest 10-K is FY2025 (period ended
  2025-12-31); latest 10-Qs are Q1–Q3 FY2026. Segments use `StatementBusinessSegmentsAxis`
  (North America, International, AWS); product lines use `ProductOrServiceAxis`
  (online stores, physical stores, third-party seller services, advertising, subscriptions,
  AWS, other), which sum the consolidated total. Price snapshot: `data/amzn_price.csv`.
- **Meta (META):** companyfacts CIK `0001326801`; latest 10-K is FY2025 (period ended
  2025-12-31); latest 10-Qs are Q1–Q3 FY2026. Segments use `StatementBusinessSegmentsAxis`
  (Family of Apps, Reality Labs); geography uses `StatementGeographicalAxis`
  (US & Canada, Europe, Asia Pacific, Rest of World). Price snapshot: `data/meta_price.csv`.
- **Tesla (TSLA):** companyfacts CIK `0001318605`; latest 10-K is FY2025 (period ended
  2025-12-31); latest 10-Qs are Q1–Q3 FY2026. Segments use `StatementBusinessSegmentsAxis`
  (Automotive, Energy Generation & Storage); geography uses `StatementGeographicalAxis`
  (US, China, Other countries). Price snapshot: `data/tsla_price.csv`.

## Third-party market estimates and historical prices

`data/{ticker}_market.json` is a separate snapshot for metrics that are not available from SEC
XBRL. It is fetched from Nasdaq endpoints and committed with provenance:

- **Forward EPS:** Nasdaq analyst earnings forecast, consensus EPS for the next unreported fiscal
  year (the first forecast year after the latest 10-K fiscal year end). The snapshot stores the
  fiscal-year label, consensus EPS, number of analysts and source.
- **Historical prices:** Nasdaq historical closes, split-adjusted. Fiscal-year-end closes are the
  last trading day on or before each fiscal-year end.
- **YTD return:** current price snapshot divided by the prior calendar-year-end close, minus 1.
  This is a price return, not a total return.
- **As-of fields:** `price_as_of` is the date of the committed price snapshot; `fetched_at` is the
  date the market snapshot was refreshed. `source` and `history_source` are stored explicitly.

The market snapshot is refreshed with `python -m mag7 market TICKER` or `make market`. The
`SEC data refresh` workflow also refreshes it. These are third-party estimates and prices, not SEC
XBRL, and are rendered in a separate “Market estimates (third-party)” section.

### Fiscal years — NVIDIA

NVIDIA's fiscal year ends in late January:

| Fiscal year | Fiscal year-end |
|---|---|
| FY2022 | 2022-01-30 |
| FY2023 | 2023-01-29 |
| FY2024 | 2024-01-28 |
| FY2025 | 2025-01-26 |
| FY2026 | 2026-01-25 |

### Fiscal years — Apple

Apple's fiscal year ends in late September:

| Fiscal year | Fiscal year-end |
|---|---|
| FY2022 | 2022-09-24 |
| FY2023 | 2023-09-30 |
| FY2024 | 2024-09-28 |
| FY2025 | 2025-09-27 |
| FY2026 | 2026-09-26 |

### Fiscal years — Microsoft

Microsoft's fiscal year ends on June 30:

| Fiscal year | Fiscal year-end |
|---|---|
| FY2022 | 2022-06-30 |
| FY2023 | 2023-06-30 |
| FY2024 | 2024-06-30 |
| FY2025 | 2025-06-30 |
| FY2026 | 2026-06-30 |

### Fiscal years — Alphabet

Alphabet's fiscal year ends on December 31:

| Fiscal year | Fiscal year-end |
|---|---|
| FY2021 | 2021-12-31 |
| FY2022 | 2022-12-31 |
| FY2023 | 2023-12-31 |
| FY2024 | 2024-12-31 |
| FY2025 | 2025-12-31 |

### Fiscal years — Amazon

Amazon's fiscal year ends on December 31:

| Fiscal year | Fiscal year-end |
|---|---|
| FY2021 | 2021-12-31 |
| FY2022 | 2022-12-31 |
| FY2023 | 2023-12-31 |
| FY2024 | 2024-12-31 |
| FY2025 | 2025-12-31 |

### Fiscal years — Meta

Meta's fiscal year ends on December 31:

| Fiscal year | Fiscal year-end |
|---|---|
| FY2021 | 2021-12-31 |
| FY2022 | 2022-12-31 |
| FY2023 | 2023-12-31 |
| FY2024 | 2024-12-31 |
| FY2025 | 2025-12-31 |

### Fiscal years — Tesla

Tesla's fiscal year ends on December 31:

| Fiscal year | Fiscal-year end |
|---|---|
| FY2021 | 2021-12-31 |
| FY2022 | 2022-12-31 |
| FY2023 | 2023-12-31 |
| FY2024 | 2024-12-31 |
| FY2025 | 2025-12-31 |

---
