# Limitations

Data caveats, model limits and non-advice notice. Back to [README](../README.md).

## Limitations

- `EntityPublicFloat` is a second-quarter market value, not a fiscal year-end value. Use the optional
  CSV for exact market capitalization.
- The FY2027 forecast is illustrative and not a consensus estimate.
- Annual segment extraction depends on the SEC continuing to use the members declared in
  `config/companies.yaml`. Quarterly segment extraction uses `StatementBusinessSegmentsAxis`
  (Compute & Networking, Graphics) and the FY2027 market-platform taxonomy. Both adapters fail
  visibly if the tags change.
- 10-Qs report cash flow cumulatively (3M/6M/9M), not quarter by quarter. The quarterly adapter
  derives Q2 and Q3 cash flow by subtracting the prior YTD figure and validates the result.
- NVIDIA changed its reportable segments in FY2027. The annual FY2022–FY2026 segment series and the
  Q3 FY2027 segment table are therefore not directly comparable; the dashboard labels both.
- Apple reports a single operating segment. The dashboard shows product categories
  (`ProductOrServiceAxis`) and geographic regions (`StatementBusinessSegmentsAxis`) as
  disaggregations, not as separate operating segments.
- Apple's latest 10-Q is Q3 FY2026; Q4 FY2026 is reported in the 10-K and the next 10-Q will be
  Q1 FY2027. The quarterly tab therefore covers Q1–Q3 FY2026.
- Apple does not break out interest expense in the income statement, so the generic renderer does
  not calculate WACC/EVA for AAPL. Its valuation tab uses reference P/E (TTM), EV/EBITDA (TTM) and FCF yield (TTM)
  multiples, not a DCF.
- Microsoft changed its reportable segments in FY2027 to **Agents & Infrastructure** and
  **Devices & Consumer**. The annual FY2022–FY2026 series uses the previous three segments; the
  dashboard labels both and does not mix them.
- Microsoft does not file a Q4 10-Q. Its Q4 FY2026 income and cash-flow figures are derived as
  `FY2026 − (Q1+Q2+Q3)`, and the balance is the FY2026 10-K balance. The quarterly tab shows a
  continuous Q2 FY2026 → Q1 FY2027 series and flags Q4 as derived.
- Microsoft's cash-flow statement includes an FX effect; the validation checks
  `CFO + CFI + CFF + FX = change in cash` explicitly.
- Alphabet's latest annual report is FY2025 because FY2026 ends on 2026-12-31; the annual series is
  FY2021–FY2025 and the quarterly tab covers Q1–Q3 FY2026.
- Alphabet's segment revenue excludes a small hedging/other reconciliation. The annual and
  quarterly segment tables add a **Hedging / other** row so they sum to total revenue; the
  geography table reconciles with a 0.5% tolerance and carries a note.
- Alphabet's Q2 FY2026 net income includes large gains from other investments. Net margin and EPS
  therefore spike in that quarter; operating margin is the cleaner comparison.
- Amazon's latest annual report is FY2025 because FY2026 ends on 2026-12-31; the annual series is
  FY2021–FY2025 and the quarterly tab covers Q1–Q3 FY2026.
- Amazon's Q2 FY2026 net income includes large investment gains, so the net margin spikes and then
  normalizes in Q3. The operating margin is the cleaner comparison.
- Amazon's FY2021–FY2023 PP&E is tagged as
  `PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization`
  rather than `PropertyPlantAndEquipmentNet`; the adapter handles both.
- Amazon's Q3 FY2026 cash plus marketable securities is below long-term debt, so the market
  snapshot shows **net debt** despite positive FY2025 net cash.
- Meta's latest annual report is FY2025 because FY2026 ends on 2026-12-31; the annual series is
  FY2021–FY2025 and the quarterly tab covers Q1–Q3 FY2026.
- Apple reports intangibles inside “Other non-current assets”. The adapter uses the reported
  `IntangibleAssetsNetExcludingGoodwill` (25.7B in FY2026) and derives the remaining other
  non-current assets, so intangibles are not mislabeled as deferred taxes.
- Meta's Q3 FY2025 included a large tax charge that pushed net income down to ~$2.7B; Q3 FY2026
  net income (~$9.9B) therefore grows +264% YoY. Operating margin (20.1% vs 40.1%) is the cleaner
  comparison.
- Family of Apps is ~98.9% of Meta revenue; Reality Labs remains loss-making. The dashboard labels
  both segments and shows the geography mix.
- Meta's recent PP&E tag includes finance leases, and intangibles can be embedded in “Other
  assets”; the adapter derives intangibles/other assets and non-current taxes as residuals to keep
  the balance sheet reconciling across years.
- Tesla's latest annual report is FY2025 because FY2026 ends on 2026-12-31; the annual series is
  FY2021–FY2025 and the quarterly tab covers Q1–Q3 FY2026.
- Tesla reports Automotive and Energy Generation & Storage; Services and Other is inside
  Automotive. The dashboard shows both segments and the US/China/Other geography mix.
- Tesla's P/E is extremely high (~322x) because earnings are depressed relative to a ~$1.2T market
  cap. Multiples are reference values, not investment advice.
- Tesla's balance includes operating lease vehicles, energy generation systems, digital assets and
  noncontrolling interests; the adapter derives “other non-current assets” and total equity so the
  balance sheet reconciles with and without NCI.
- `companyfacts` may contain restatements. The script picks the most recently filed 10-K value for
  each fiscal year-end.
- Customer concentration (two customers = 22% + 14% of FY2026 revenue) and geographic revenue
  (31% outside the US) come from the FY2026 10-K narrative, not from the XBRL companyfacts dataset.
- Other current assets are derived from the current-assets total. Non-current asset and liability
  components are validated in the Financial Statements tab; non-marketable equity is included in
  “Other assets” in FY2022–FY2024 and separate in FY2025–FY2026.
- The embedded plotly.js version depends on the pinned Plotly version (`7.1.0`). Changing the
  dependency changes the HTML hash and may change chart rendering.
- Cash-flow reconciliation allows small differences between `CFO + CFI + CFF` and the change in
  cash. Not every adapter stores an explicit `fx_effect`, so FX and rounding can explain the gap.
- Price snapshots are per-company files and can be one trading day apart. The date is shown next to
  each price; the dashboard does not claim a single synchronized close.
- The comparison payload exposes the prior-year 10-Q accession as `filings.prior_year_10q`; the
  normalized `prior_year` block itself stores values only.
- Altman's market-based Z uses `EntityPublicFloat` (the latest market value in the dataset), not
  the current price. The book-equity Z is the conservative reference.
- The valuation uses the committed price snapshots (`data/nvda_price.csv`, `data/aapl_price.csv`).
  Refresh them manually with `python -m mag7 price NVDA` / `python -m mag7 price AAPL`; the
  dashboards do not fetch live prices at render time.
- `fetch_nvda_price.py` fails loudly if Nasdaq changes its timestamp format; update the parser if
  that happens rather than silently stamping today's date.
- Relative multiples are reference ranges, not live peer medians. The DCF is deliberately
  conservative and highly sensitive to WACC, terminal growth and margin assumptions.
- The dashboard is an analytical tool, **not investment advice**.

---

- Forward P/E uses third-party consensus EPS, not company guidance or SEC XBRL. Consensus can
  differ by provider; the snapshot stores the source and fetch date. It is not part of the audited
  SEC dataset.
- The historical P/E median uses the last five fiscal years available in the annual dataset.
  A ten-year median is not computed. Non-positive earnings years are excluded; AMZN currently uses
  four positive years.
- YTD return is a price return from the prior calendar-year-end close and excludes dividends.
  Price snapshots can be one trading day apart (NVDA 2026-12-09; others 2026-12-10).
- Historical prices are split-adjusted Nasdaq closes. They are third-party market data and are not
  covered by the SEC validation checks.
