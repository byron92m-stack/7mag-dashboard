# Changelog

## 1.1.0 — 2026-12-15

- Added a separate third-party market snapshot (`data/{ticker}_market.json`) from Nasdaq:
  consensus forward EPS, split-adjusted historical closes, prior-year-end close and as-of metadata.
- Added Forward P/E, 5Y median P/E and YTD price return to the generic company dashboards, the
  NVDA dashboard and the Mag7 comparison, in a clearly separated “Market estimates (third-party)”
  section.
- Added `mag7 market TICKER` and `make market` to refresh the snapshot; `make update` and the SEC
  refresh workflow now refresh it alongside filings.
- Added `mag7/analytics/market_metrics.py`, `mag7/companies/market.py`, `mag7/render/market.py`,
  unit/regression tests, ADR 0003 and documentation of the third-party provenance and limits.
- No changes to SEC-reported metrics or valuation models; golden HTML hashes were updated for the
  new market-estimates sections.

## 1.0.14 — 2026-12-11

Maintenance release for dependency and GitHub Actions updates. No metric, model or dashboard
changes; the golden HTML hashes are unchanged.

- Bump `plotly` from 7.1.0 to 7.2.0.
- Bump `actions/checkout` from 4.4.0 to 7.0.1.
- Bump `actions/setup-python` from 5.6.0 to 7.1.0.
- Bump `actions/deploy-pages` from 4.0.5 to 5.0.1.
- Bump `actions/configure-pages` from 5.0.0 to 6.0.0.
- Bump `peter-evans/create-pull-request` from 6.1.0 to 8.1.3.

## 1.0.13 — 2026-12-11

- Security hardening: escaped every dynamic string in the generic and NVIDIA renderers, including
  table headers/cells, KPI metadata and inline Plotly JSON. Added synthetic XSS regression tests.
- CI now runs with `permissions: contents: read`; the gitleaks archive is checksum-verified;
  `pip-audit` is pinned and Dependabot watches pip and GitHub Actions.
- The SEC refresh workflow runs non-hash tests before accepting new golden hashes, and the PR body
  states that review/branch protection is the integrity gate.
- SEC XML parsing now rejects DTD/entity declarations and documents over 100 MB; cache paths are
  sanitised before use.
- Added the adversarial security review to `docs/audit/`, updated the threat model and checklist,
  and documented the remaining CSP/lockfile/CodeQL/SBOM backlog.

## 1.0.12 — 2026-12-11

- Editorial cleanup: AAPL no longer shows a duplicate `EPS (TTM)` row when its valuation basis is
  FY. Companies with a newer 10-Q keep both `EPS (TTM)` and `EPS (FY)`.
- No metric changes. The AAPL golden hash was updated intentionally.

## 1.0.11 — 2026-12-11

- Labeled the NVIDIA DCF as using a FY2026 actual revenue base. FY2027E is explicitly not used in
  the DCF to avoid double counting the projected year; the KPI, table, reverse DCF and methodology
  now state the base.
- Added `shares_as_of` to the comparison payload, basis table and both the generic and NVIDIA
  valuation tables.
- Exposed the prior-year 10-Q filing in the comparison payload as `filings.prior_year_10q`.
- Fixed the generic dashboard basis labels: AAPL now shows `P/E (FY)`, `EV/EBITDA (FY)` and
  `FCF yield (FY)` consistently with the comparison, and duplicate FY rows are omitted.
- Included non-current marketable securities in EVA invested capital when present. NVDA's current
  value is zero, so published values are unchanged.
- Labeled Altman's market-based Z as `EntityPublicFloat` and corrected the
  `implied_terminal_growth` docstring.
- Added the independent financial review and disposition to `docs/audit/`, and updated the
  methodology, data-sources and limitations notes.

## 1.0.10 — 2026-12-11

- Added `SECURITY.md` with supported versions, private vulnerability reporting, scope and the
  security model.
- Added `docs/audit/` with the December 2026 internal audit, threat model, evidence, findings and
  a reusable release checklist.
- The audit records no critical or high findings; low and informational observations are open for
  the next release cycle.
- No runtime changes; the published HTML is unchanged.

## 1.0.9 — 2026-12-11

- Extracted the NVIDIA EVA/WACC, DCF/reverse DCF and Altman models into
  `mag7/analytics/eva.py`, `dcf.py` and `altman.py`.
- The renderer now only maps normalized data into the model inputs and renders the
  results; the EVA capital charge comes from `EvaSeries` and the DCF table derives
  its assumptions from `DCF_SCENARIOS`.
- Added unit tests with independent worked examples, NVDA known-good regression tests
  and a wiring test that the renderer calls the extracted models.
- Updated the architecture map, methodology and glossary. Published HTML is unchanged.

## 1.0.8 — 2026-12-11

- Centralized TTM period selection in `company_metrics.ttm_from_reports`, removing the
  duplicated `_ttm` / `_ttm_flow` adapters from the comparison and company renderers.
- The canonical adapter uses the last non-`None` annual point, so a trailing `None` can no
  longer make the comparison and company dashboards disagree.
- Added regression tests for the trailing-`None` case and the FY fallback.

## 1.0.7 — 2026-12-10

- Comparison valuation cells now show `(FY)` when a metric falls back to FY, and the basis
  table lists `FY fallbacks`.
- `metric_basis` / `fallback_metrics` now cover `ev_ebitda_ttm`, `fcf_yield_ttm` and the
  other displayed valuation metrics.
- Remaining labels now use canonical names: landing page, README, comparison prose and the
  NVIDIA relative-valuation rows.
- Fixed Microsoft Q4 derived weighted-average shares, which could be negative because share
  counts are not additive across periods.

## 1.0.6 — 2026-12-10

- Fixed code-review findings on v1.0.5: the comparison TTM window now names the correct
  prior YTD period, the comparison CLI reads `fcf_ttm`, and FCF is computed as CFO − capex
  before using a stored fallback.
- TTM EPS and market capitalization now use the latest reported diluted share count
  (10-Q when newer than the 10-K).
- The comparison valuation table shows TTM primary with an explicit FY secondary for
  P/E, EV/EBITDA and FCF yield.
- NVIDIA valuation labels state their FY basis and use the latest share count; ROIC remains
  `ROIC (EVA, net capital)`.
- FY fallbacks are labelled visibly, and the comparison payload exposes `metric_basis`,
  `fallback_metrics`, `pe_fy`, `ev_ebitda_fy` and `fcf_yield_fy`.

## 1.0.5 — 2026-12-10

- Added `mag7/analytics/company_metrics.py` as the canonical derived-metric
  module (TTM, balance context, net cash, EBITDA, FCF, P/E, EV, FCF yield, ROIC).
- Made TTM primary and FY secondary for EV/EBITDA and FCF yield; P/E labels now
  state the basis explicitly.
- Renamed comparison JSON fields to `pe_ttm`, `ev_ttm`, `ebitda_ttm`,
  `fcf_ttm`, `ev_ebitda_ttm`, `fcf_yield_ttm`, `roic_gross_capital`,
  `balance_date` and `ttm_window`.
- Added explicit `ROIC (EVA, net capital)` labels to NVIDIA and `ROIC
  (comparison, gross capital)` to the comparison.
- Added GLOSSARY.md and ADRs for the two ROIC bases and TTM-primary policy.

## 1.0.4 — 2026-12-10

- Split the engineering manual into `docs/`: company snapshots, data sources,
  architecture, getting started, methodology, operations and limitations.
- Reduced `README.md` to the portfolio entry point, quick start and doc index.
- Fixed relative links after the move.

## 1.0.3 — 2026-12-10

- Added a portfolio-focused README header: badges, screenshots, five-minute
  tour, architecture diagram, repository map and status.
- Added repository topics for finance, SEC/XBRL, Python, data engineering and
  open source discovery.

## 1.0.2 — 2026-12-10

- Pinned every GitHub Action to a commit SHA.
- Declared NVDA `data_quality.derived_fields` for annual and quarterly
  residual balances; outputs and figures are unchanged.
- Extended data-quality tests to cover NVDA quarterly residuals.

## 1.0.1 — 2026-12-10

- Added formula and edge-case tests: TTM rules, derived Q4, negative
  equity/multiples, restatements, missing tags and known net-cash/ROIC values.
- Added a visible-text check that fails if any dashboard renders Spanish.

## 1.0.0 — 2026-12-10

First stable release.

- Seven company dashboards and the Mag7 TTM comparison, all self-contained
  and English-only.
- GitHub Pages deployed from a build artifact; generated HTML is not versioned.
- CI runs tests, dashboard/hash verification, `pip-audit` and `gitleaks`.
- Shared SEC/fiscal/quarterly base for the generic adapters.
- Quarterly update runbook (`make update TICKER=...`) and a scheduled SEC data
  refresh workflow that opens a review PR.

## 0.9.10 — 2026-12-10

- Documented `make check`, `pip-audit` and `gitleaks` in the README.

## 0.9.9 — 2026-12-10

- Added `make check` (tests + build + HTML hash verification).
- CI now runs `pip-audit`, a pinned gitleaks secret scan and pip dependency caching.
- Documented the retired `nvda-dashboard` Pages URL and the new
  `7mag-dashboard` URL.
- Updated the GitHub repository description for the seven-company scope.

## 0.9.8 — 2026-12-10

- Added `mag7/companies/base.py` with shared SEC client, fiscal, instance
  parsing and quarterly fact helpers.
- Migrated the six generic annual/quarterly adapters to the shared base;
  removed ~1,300 duplicated lines while keeping JSON/HTML outputs unchanged.
- NVIDIA keeps its custom adapter and NVDA-specific parsing.

## 0.9.7 — 2026-12-10

- Removed the eight generated dashboard HTML files from git tracking.
- Pages now serves them exclusively from the GitHub Actions artifact.
- Repository growth from rebuilds stops here; local builds still create the
  files at the repository root.

## 0.9.6 — 2026-12-10

- Added a GitHub Pages artifact workflow (`pages.yml`) that builds all
  dashboards and deploys `_site/` with `actions/deploy-pages`.
- Added `tests/golden_html.json`; HTML golden checks now use SHA256 hashes
  instead of committed multi-megabyte files.
- Added `make hashes` to refresh the manifest after an intentional UI change.
- Prepared generated dashboards to be removed from git tracking.

## 0.9.5 — 2026-12-10

- Renamed the GitHub repository to `7mag-dashboard` and updated all clone,
  Pages, README, AGENTS and landing-page references.

## 0.9.4 — 2026-12-10

- Replaced seven duplicated Nasdaq price adapters with one shared
  `mag7/companies/price.py`; tenant modules are thin compatibility wrappers.
- Updated the CLI to use the shared price fetcher.
- Added parser/CSV tests for the price pipeline.

## 0.9.3 — 2026-12-10

- Removed the generation date from the comparison JSON and added a
  `write_data=False` path for tests, fixing CI drift on later days.
- Apple intangibles now use the reported `IntangibleAssetsNetExcludingGoodwill`;
  other non-current assets are derived and declared in `data_quality`.
- Clarified that net cash includes marketable securities, current and non-current.
- Fixed remaining Spanish UI labels and added HTML language/ARIA regression tests.
- Added ARIA tabpanel/keyboard support to the NVDA dashboard.
- Added curl/subprocess timeouts and removed local usernames from docs.

## 0.9.2 — 2026-12-10

- Translated all dashboards, the landing page, README, configuration labels,
  validation messages and CLI errors to English.
- Removed the NVDA Spanish-to-English translation layer; the renderer is now
  written directly in English.
- Regenerated all normalized JSON files and self-contained dashboards.

## 0.9.1 — 2026-12-10

Audit remediation.

- Fixed `mag7 fetch` for all seven tenants; removed the dead NVDA-only guard.
- SEC client no longer impersonates a browser. Network downloads require
  `SEC_USER_AGENT`; offline builds keep working with the local caches.
- Validations now distinguish independent checks from informational identities.
  Residual fields are declared in `data_quality.derived_fields`.
- Annual JSON files include `filings` (original 10-K accession and filing date).
- Net cash uses one definition across tenants: cash + short-term investments +
  marketable securities − total financial debt (current + non-current +
  commercial paper). Strategic non-marketable/long-term investments are excluded.
- Company dashboards show P/E TTM next to P/E FY; the comparison uses TTM only.
- Comparison ROIC uses gross capital (equity + total debt) to avoid cash distortions.
- Added CI (`pytest -m "not raw"` + dashboard drift check), the `raw` pytest marker,
  and CLI/data-quality tests.
- Fixed negative formatting (`-$46.9B`), stale landing-page tab count, and added
  ARIA roles/keyboard navigation to tabs.

## 0.9.0 — 2026-12-10

- Added the Mag7 TTM comparison dashboard with cross-company conclusions and
  strengths/weaknesses/risks/opportunities.
- Added `mag7 compare`, `config/narratives.yaml`, and `data/mag7_comparison.json`.

## 0.8.0 — 2026-12-10

- Added Tesla (TSLA) with Automotive, Energy, US/China/Other segments.
- Completed the seven-company landing page.

## 0.7.0 and earlier

- NVDA custom dashboard, then Apple, Microsoft, Alphabet, Amazon and Meta tenants.
- Shared SEC client, fiscal-calendar helpers, generic renderer and golden tests.
