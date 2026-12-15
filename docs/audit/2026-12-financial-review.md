# Independent financial review — December 2026

## Metadata

| Field | Value |
|---|---|
| Source | Independent financial review provided by the maintainer |
| Reviewed release | `v1.0.10` (`22227ff`) |
| Review date | 2026-12-11 |
| Relationship to internal audit | Post-audit addendum to [2026-12-internal-audit.md](2026-12-internal-audit.md) |
| Result | 0 critical, 1 high, 2 medium, 5 low, 4 informational |
| Disposition | High and medium findings resolved in `v1.0.11`; low findings resolved or documented |

## Summary

The review found the data extraction, TTM comparison, EVA/WACC and Altman models defensible. The
main issue was the DCF: it uses FY2026 actual revenue as its starting point while the dashboard
also publishes a FY2027E forecast, and the base year was not disclosed. The formula and table were
consistent with the code, but the presentation could be read as a current-year valuation.

The review also found missing share-count dates, a stale internal-audit statement, an unlabelled
`EntityPublicFloat` input in the Altman market variant, a missing prior-10-Q accession in the
comparison payload, inconsistent AAPL basis labels, and minor documentation gaps.

## Findings and disposition

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| F-01 | High | DCF starts from FY2026 actual revenue while FY2027E is published; base year was not disclosed. | Resolved by disclosure: KPI, DCF table, reverse DCF and methodology now state the FY2026 actual base and explain that FY2027E is not used to avoid double counting. Values are unchanged. |
| F-02 | Medium | Market cap and P/E did not publish the date of the diluted share count. | Resolved: `shares_as_of` is in the comparison payload, the basis table, and both the generic and NVIDIA valuation tables. |
| F-03 | Medium | Internal audit claimed no high findings, but the financial review found F-01. | Resolved: this addendum records the finding and disposition; the internal audit links to it. |
| F-04 | Low | Altman market Z used `EntityPublicFloat` but was labelled “market capitalization.” | Resolved: labelled `EntityPublicFloat (FY2026 Q2 market value)` in the dashboard and methodology. |
| F-05 | Low | The prior-year 10-Q accession was not exposed in the comparison payload. | Resolved: `filings.prior_year_10q` exposes the prior-year 10-Q end, filing date and accession. |
| F-06 | Low | AAPL showed “P/E (TTM)” in its dashboard and “(FY)” in the comparison. | Resolved: the generic renderer labels the metric by its actual basis; AAPL now shows FY consistently. |
| F-07 | Low | EVA invested capital excluded non-current marketable securities. | Resolved: the NVIDIA renderer includes `marketable_securities_noncurrent` when present. NVDA’s current value is zero, so published values do not change. |
| F-08 | Low | `implied_terminal_growth` docstring said “target in percent” although the target is a price. | Resolved: docstring corrected. |
| I-01 | Informational | Cash-flow reconciliation has no explicit `fx_effect` in every adapter. | Documented in `docs/limitations.md`; the reconciliation tolerance covers FX and rounding. |
| I-02 | Informational | A review brief quoted stale test counts (63/49) instead of 101/87. | Corrected in this package and `README.md`; the current counts are in the audit evidence. |
| I-03 | Informational | WACC uses `EntityPublicFloat`, which is not the current market cap. | Documented in methodology and `docs/data-sources.md`; the effect is immaterial at NVDA’s debt level. |
| I-04 | Informational | NVDA price snapshot is one trading day older than the other companies. | Documented in `docs/limitations.md`; each price file carries its own as-of date. |

## DCF decision

The review offered two acceptable paths: rebase the DCF to FY2027E or label the FY2026 base. The
maintainer chose **label the FY2026 actual base** because:

- the dashboard already presents the DCF as a conservative downside anchor, not the primary
  valuation;
- rebasing to FY2027E without recalibrating the growth path would apply the first DCF growth year
  on top of an already projected year;
- labelling preserves the audited published values and makes the temporal basis explicit.

If a current-year DCF is required later, it should be a separate scenario with its own growth path,
not a silent rebase.

## Verification

- `pytest -q`: 104 passed.
- `pytest -q -m "not raw"`: 90 passed, 14 deselected.
- `make check`: OK; golden hashes updated intentionally for the label changes.
- CI and Deploy Pages green for the remediation commit.
- Published HTML compared with local SHA256 after deployment.

## Post-addendum cleanup

The remaining cosmetic observation from the `v1.0.11` verification is resolved in `v1.0.12`: AAPL
no longer shows a duplicate `EPS (TTM)` row when the latest report is the 10-K. Companies with a
newer 10-Q still show both `EPS (TTM)` and `EPS (FY)`. No metric changed.

## Post-addendum market estimates

Forward P/E, 5Y median P/E and YTD were added later as a separate third-party market snapshot
(`data/*_market.json`) from Nasdaq endpoints. They are labelled “Market estimates (third-party)”,
keep source and as-of fields, and do not enter the SEC-reported TTM/FY tables or the DCF. Consensus
EPS is not company guidance and can differ across providers; the 5Y window and price-return YTD
definition are documented in `docs/limitations.md`.

## Residual risk

The DCF remains a FY2026-based downside anchor. It is not a current-price valuation, and the
dashboard now says so. The other findings are disclosure or provenance improvements; no financial
formula changed except the inclusion of non-current marketable securities in EVA, which is zero for
the current NVDA data.
