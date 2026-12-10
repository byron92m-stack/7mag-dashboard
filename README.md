# Mag7 Financial Dashboards

[![CI](https://github.com/byron92m-stack/7mag-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/byron92m-stack/7mag-dashboard/actions/workflows/ci.yml)
[![Deploy Pages](https://github.com/byron92m-stack/7mag-dashboard/actions/workflows/pages.yml/badge.svg)](https://github.com/byron92m-stack/7mag-dashboard/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Content: CC BY 4.0](https://img.shields.io/badge/content-CC%20BY%204.0-lightgrey.svg)](LICENSE-CONTENT.md)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

Self-contained financial dashboards for the seven Magnificent Seven companies, built from official
**SEC XBRL** filings. Each company is one offline HTML file; a cross-company TTM view compares
growth, margins, cash generation, returns and valuation. No server, no database, no live API needed
to open the dashboards.

**Live demo:** [https://byron92m-stack.github.io/7mag-dashboard/](https://byron92m-stack.github.io/7mag-dashboard/)<br>
**Comparison:** [https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html](https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html)<br>
**Repository:** [https://github.com/byron92m-stack/7mag-dashboard](https://github.com/byron92m-stack/7mag-dashboard)

> Renamed from `nvda-dashboard`. The old Pages URL is retired; use the `7mag-dashboard` URL.

![Landing page](docs/images/landing.png)

## What this demonstrates

- **Data engineering:** SEC XBRL extraction, normalization, caching, provenance and validation.
- **Financial analysis:** TTM windows, margins, FCF, ROIC, Rule of 40, relative valuation, DCF and
  reverse DCF.
- **Software engineering:** typed Python, shared adapter base, golden tests, hash manifests and CI.
- **Security and operations:** no PII or secrets, declared SEC contact, `pip-audit`, `gitleaks`,
  and GitHub Pages deployed from a build artifact.

## Five-minute tour

1. Open the [landing page](https://byron92m-stack.github.io/7mag-dashboard/) and pick a company.
2. Compare all seven in the [TTM view](https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html).
3. In the comparison, open **Comparison table**, **Cash and balance sheet** and **Conclusions**.
4. Read the [architecture](#architecture), [data sources](#data-sources) and [validation](#validation).
5. Run `make test` (no SEC caches needed) or `make check` (tests + build + hashes).

![TTM comparison](docs/images/comparison-table.png)

## Architecture

```mermaid
flowchart LR
  SEC["SEC XBRL<br/>companyfacts + 10-K/10-Q"] --> AD["Company adapters"]
  AD --> JSON["Normalized JSON"]
  JSON --> VAL["Validation + provenance"]
  JSON --> CMP["TTM comparison"]
  VAL --> HTML["Self-contained HTML"]
  CMP --> HTML
  HTML --> PAGES["GitHub Pages artifact"]
```

The renderer embeds Plotly, CSS and data in one file. The build is deterministic; generated HTML is
compared against `tests/golden_html.json` instead of being committed.

![NVDA dashboard](docs/images/nvda.png)

## Status

- **Version:** 1.0.3
- **Scope:** 7 companies + Mag7 TTM comparison
- **Tests:** 64 total; 50 run without SEC caches
- **Language:** English-only UI and code
- **Data:** latest available 10-K/10-Q per company; prices are a Nasdaq snapshot, not real time
- **Deployment:** GitHub Pages from an Actions artifact
- **Not investment advice**

## Repository map

| Path | What lives there |
|---|---|
| `mag7/companies/` | Company adapters, shared SEC/fiscal base, Nasdaq prices |
| `mag7/analytics/` | Ratio helpers and the TTM comparison model |
| `mag7/render/` | Plotly renderers: NVDA custom, generic company, Mag7 comparison |
| `config/` | Company registry, balance rows, segment maps and narratives |
| `tests/` | Golden JSON, formula/edge cases, HTML language/ARIA and hash manifest |
| `.github/workflows/` | CI, Pages artifact deployment and scheduled SEC refresh |
| `tools/` | Golden hash manifest updater |

## Deep dive

- [Data sources](#data-sources)
- [Project structure](#project-structure)
- [Quick start](#quick-start)
- [Quarterly update runbook](#quarterly-update-runbook)
- [Methodology](#methodology)
- [Validation](#validation)
- [Limitations](#limitations)

> The rest of this file is the engineering manual: company snapshots, formulas, operations and
> limitations.

## Companies

| Ticker | Company | Status | Dashboard |
|---|---|---|---|
| **NVDA** | NVIDIA Corporation | Implemented (FY2022–FY2026 + Q3 FY2027) | [`nvda_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/nvda_dashboard.html) |
| **AAPL** | Apple Inc. | Implemented (FY2022–FY2026 + Q1–Q3 FY2026) | [`aapl_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/aapl_dashboard.html) |
| **MSFT** | Microsoft Corporation | Implemented (FY2022–FY2026 + Q1 FY2027) | [`msft_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/msft_dashboard.html) |
| **GOOGL** | Alphabet Inc. | Implemented (FY2021–FY2025 + Q1–Q3 FY2026) | [`googl_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/googl_dashboard.html) |
| **AMZN** | Amazon.com, Inc. | Implemented (FY2021–FY2025 + Q1–Q3 FY2026) | [`amzn_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/amzn_dashboard.html) |
| **META** | Meta Platforms, Inc. | Implemented (FY2021–FY2025 + Q1–Q3 FY2026) | [`meta_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/meta_dashboard.html) |
| **TSLA** | Tesla, Inc. | Implemented (FY2021–FY2025 + Q1–Q3 FY2026) | [`tsla_dashboard.html`](https://byron92m-stack.github.io/7mag-dashboard/tsla_dashboard.html) |
| **MAG7** | Cross-company comparison | Implemented (TTM) | [`mag7_comparison.html`](https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html) |

The comparison dashboard is live and closes the final phase of the project.

The registry lives in [`config/companies.yaml`](config/companies.yaml). Adding a company means
adding its tag/segment mappings and a thin normalization adapter; the SEC client, fiscal-calendar
helpers and renderer are shared.

---

## NVIDIA dashboard

The NVDA dashboard covers five fiscal years, from **FY2022** (ended January 30, 2022) to **FY2026**
(ended January 25, 2026), plus the **Q3 FY2027** quarter ended October 25, 2026 (10-Q filed
December 9, 2026).

### What the dashboard includes

Eleven tabs and sixteen unique charts (seventeen Plotly containers, because the EVA chart appears in
both the Overview and WACC/EVA tabs):

| Tab | Contents |
|---|---|
| **Overview** | Revenue vs net income, margins, debt vs equity vs cash, EVA and ROIC vs WACC |
| **Q3 FY2027** | Latest 10-Q: quarterly income statement, balance sheet, cash flow, margins, segments and geography |
| **Financial Statements** | Five-year income statement, balance sheet, and validated non-current components |
| **Cash Flow** | CFO, CFI, CFF, free cash flow, capex, buybacks and dividends |
| **Ratios** | Liquidity, solvency, profitability and efficiency ratios |
| **Segments** | Revenue by market: Data Center, Gaming, Professional Visualization, Automotive, OEM & Other |
| **WACC / EVA** | Cost of capital, economic value added, ROIC and spread |
| **Valuation** | Current price, fair value range, relative multiples, DCF scenarios and reverse DCF |
| **Risks** | Financial and strategic risk matrix, mitigation plan, methodologies |
| **FY2027 Forecast** | Base-case projection, sensitivity analysis and budget KPIs |
| **Conclusions** | Findings, prioritized recommendations and trend summary |

The HTML is **fully self-contained** (~5 MB): Plotly.js, CSS, data and JavaScript are embedded in
one file. It works offline and can be shared by email or WhatsApp.

### FY2026 snapshot

| Metric | FY2026 |
|---|---:|
| Revenue | $215.9B |
| Net income | $120.1B |
| Gross margin | 71.1% |
| ROIC | 99.8% |
| WACC | 13.8% |
| EVA | $88.7B |
| Net cash | $54.1B |
| Data Center share | 89.7% of revenue |

These values come from the FY2026 10-K and are recalculated every time the dashboard is generated.

### Q3 FY2027 snapshot (10-Q filed 2026-12-09)

| Metric | Q3 FY2027 | Q3 FY2026 | YoY |
|---|---:|---:|---:|
| Revenue | $115.8B | $57.0B | +103.2% |
| Gross margin | 74.8% | 73.4% | +1.4 pp |
| Operating margin | 66.9% | 63.2% | +3.7 pp |
| Net income | $65.3B | $31.9B | +104.6% |
| Diluted EPS | $2.70 | $1.30 | +107.7% |
| Data Center revenue | $107.6B | $51.2B | +110.1% |
| Edge Computing revenue | $8.2B | $5.8B | +42.2% |

Nine-month FY2027 totals: revenue **$293.7B**, net income **$183.3B**, operating cash flow
**$122.7B**, capex **$8.9B** and free cash flow **$113.8B**. The Q3 10-Q also reports the new
reportable segments **Compute & Networking** and **Graphics**; the dashboard keeps the old
five-market annual series for FY2022–FY2026 and flags that they are not directly comparable with
the FY2027 presentation.

### Valuation snapshot (2026-12-09)

| Metric | Value |
|---|---:|
| Current price (Nasdaq close) | $132.91 |
| Fair value base | $194.21 |
| Fair value range | $165.25–$220.50 |
| Upside/downside vs base | +46.1% |
| Verdict | Undervalued |
| P/E (FY2026) | 27.1x |
| P/E TTM | 14.4x |
| EV/EBITDA (FY2026) | 24.0x |
| P/FCF (FY2026) | 33.7x |
| DCF base (conservative) | $52.22 |

The dashboard reads `data/nvda_price.csv`. Refresh the price with
`.venv/bin/python fetch_nvda_price.py`; the committed CSV keeps the HTML build offline and
reproducible. The valuation is model-based, not investment advice.

---

## Apple dashboard

Apple's dashboard is rendered by the generic multi-company renderer
([`mag7/render/company.py`](mag7/render/company.py)) and covers FY2022–FY2026 plus the latest three
10-Qs (Q1–Q3 FY2026). Apple's fiscal year ends in late September.

### Apple FY2026 snapshot

| Metric | FY2026 |
|---|---:|
| Revenue | $478.8B |
| Net income | $132.2B |
| Gross margin | 48.8% |
| Operating margin | 33.0% |
| Net margin | 27.6% |
| Diluted EPS | $8.98 |
| Free cash flow | $136.1B |
| Net cash | $56.8B |
| Total debt | $80.1B |

FY2026 revenue mix: iPhone **$254.1B**, Services **$123.3B**, Mac **$37.9B**,
Wearables/Home/Accessories **$35.6B**, iPad **$27.9B**. By region: Americas **$198.1B**,
Europe **$127.6B**, Greater China **$82.4B**, Japan **$30.9B**, Rest of Asia Pacific **$39.9B**.

### Apple Q3 FY2026 snapshot (10-Q filed 2026-07-31)

| Metric | Q3 FY2026 | Q3 FY2025 | YoY |
|---|---:|---:|---:|
| Revenue | $109.4B | $94.0B | +16.4% |
| Gross margin | 50.1% | 46.3% | +3.8 pp |
| Operating margin | 32.6% | 29.6% | +3.0 pp |
| Net income | $29.8B | $23.4B | +27.1% |
| Diluted EPS | $2.02 | $1.57 | +28.7% |

Nine-month FY2026 totals: revenue **$364.4B**, net income **$101.5B**, free cash flow **$110.2B**.
The Q4 FY2026 quarter is reported in the 10-K; the next 10-Q will be Q1 FY2027 (December 2026).

**Market snapshot:** price **$350.39** (2026-12-10), market cap **~$5.16T**, P/E **39.0x**,
FCF yield **2.6%**. Multiples are reference values, not investment advice.

---

## Microsoft dashboard

Microsoft's dashboard covers FY2022–FY2026 plus a continuous Q2 FY2026 → Q1 FY2027 quarterly
series. Q4 FY2026 is derived from the 10-K because Microsoft does not file a Q4 10-Q.

### Microsoft FY2026 snapshot

| Metric | FY2026 |
|---|---:|
| Revenue | $331.8B |
| Net income | $133.7B |
| Gross margin | 67.9% |
| Operating margin | 46.8% |
| Net margin | 40.3% |
| Diluted EPS | $17.95 |
| Free cash flow | $67.0B |
| Net cash | $36.5B |
| Total debt | $40.3B |

FY2026 segments: Productivity & Business Processes **$140.0B**, Intelligent Cloud **$137.8B**,
More Personal Computing **$54.1B**.

### Microsoft Q1 FY2027 snapshot (10-Q filed 2026-10-28)

| Metric | Q1 FY2027 | Q1 FY2026 | YoY |
|---|---:|---:|---:|
| Revenue | $92.3B | $77.7B | +18.8% |
| Gross margin | 67.8% | 68.6% | -0.8 pp |
| Operating margin | 49.8% | 47.3% | +2.5 pp |
| Net income | $36.6B | $27.7B | +32.0% |
| Diluted EPS | $4.92 | $3.72 | +32.3% |

The Q1 FY2027 10-Q reports the new segments **Agents & Infrastructure** ($76.8B) and
**Devices & Consumer** ($15.5B). The annual FY2022–FY2026 segment series uses the previous three
segments and is labelled as not directly comparable.

**Market snapshot:** price **$459.48** (2026-12-10), market cap **~$3.42T**, P/E TTM **24.0x**
(FY2026 **25.6x**), FCF yield **2.0%**. Multiples are reference values, not investment advice.

---

## Alphabet dashboard

Alphabet's dashboard covers FY2021–FY2025 plus the latest three 10-Qs (Q1–Q3 FY2026). Because
Alphabet's fiscal year ends in December, FY2026 is still open; the latest annual report is FY2025.

### Alphabet FY2025 snapshot

| Metric | FY2025 |
|---|---:|
| Revenue | $402.8B |
| Net income | $132.2B |
| Gross margin | 59.7% |
| Operating margin | 32.0% |
| Net margin | 32.8% |
| Diluted EPS | $10.81 |
| Free cash flow | $73.3B |
| Net cash | $78.3B |
| Total debt | $48.5B |

FY2025 segments: Google Services **$342.7B**, Google Cloud **$58.7B**, Other Bets **$1.5B**.

### Alphabet Q3 FY2026 snapshot (10-Q filed 2026-10-29)

| Metric | Q3 FY2026 | Q3 FY2025 | YoY |
|---|---:|---:|---:|
| Revenue | $127.6B | $102.3B | +24.7% |
| Gross margin | 59.7% | 59.6% | +0.1 pp |
| Operating margin | 31.8% | 30.5% | +1.3 pp |
| Net income | $26.5B | $35.0B | -24.3% |
| Diluted EPS | $2.12 | $2.87 | -26.1% |

Q3 FY2026 segments: Google Services **$96.3B**, Google Cloud **$30.7B**, Other Bets **$0.4B**.
Geography: US **$67.7B**, EMEA **$32.7B**, Asia Pacific **$19.9B**, Americas ex-US **$7.1B**.

> **Note:** 9M FY2026 includes material gains from other investments (`Other income`), so net
> income and net margin are not comparable with operating results. The quarterly tab shows both
> metrics; operating margin is the cleanest reference.

**Market snapshot:** price **$272.42** (2026-12-10), market cap **~$3.33T**, P/E TTM **14.1x**
(FY2025 **25.2x**).
Multiples are reference values, not investment advice.

---

## Amazon dashboard

Amazon's dashboard covers FY2021–FY2025 plus Q1–Q3 FY2026. FY2026 is still open because Amazon's
fiscal year ends on December 31; the latest annual report is FY2025.

### Amazon FY2025 snapshot

| Metric | FY2025 |
|---|---:|
| Revenue | $716.9B |
| Net income | $77.7B |
| Gross margin | 50.3% |
| Operating margin | 11.2% |
| Net margin | 10.8% |
| Diluted EPS | $7.17 |
| Free cash flow | $7.7B |
| Net cash | $54.2B |
| Total debt | $68.9B |

FY2025 segments: North America **$426.3B**, International **$161.9B**, AWS **$128.7B**.

### Amazon Q3 FY2026 snapshot (10-Q filed 2026-10-30)

| Metric | Q3 FY2026 | Q3 FY2025 | YoY |
|---|---:|---:|---:|
| Revenue | $201.9B | $180.2B | +12.1% |
| Gross margin | 53.2% | 50.5% | +2.7 pp |
| Operating margin | 13.9% | 12.5% | +1.4 pp |
| Net income | $20.7B | $21.2B | -2.4% |
| Diluted EPS | $1.89 | $1.95 | -3.1% |

Q3 FY2026 segments: North America **$112.9B**, International **$43.1B**, AWS **$46.0B**.
Product mix: online stores **$68.5B**, third-party seller services **$46.5B**, AWS **$46.0B**,
advertising **$19.6B**, subscriptions **$14.0B**, physical stores **$5.7B**, other **$1.6B**.

> **Note:** Q2 FY2026 includes material gains from investments in other companies, so quarterly
> net income jumps to ~$62.6B and then returns to ~$20.7B in Q3. Operating margin is the most
> stable reference. In addition, at the end of Q3 FY2026 Amazon moves to **net debt** because of
> heavy AI capex.

**Market snapshot:** price **$249.69** (2026-12-10), market cap **~$2.70T**, P/E TTM **20.1x**
(FY2025 **34.8x**).
Multiples are reference values, not investment advice.

---

## Meta dashboard

Meta's dashboard covers FY2021–FY2025 plus Q1–Q3 FY2026. Meta's fiscal year ends on December 31;
the latest annual report is FY2025.

### Meta FY2025 snapshot

| Metric | FY2025 |
|---|---:|
| Revenue | $201.0B |
| Net income | $60.5B |
| Gross margin | 82.0% |
| Operating margin | 41.4% |
| Net margin | 30.1% |
| Diluted EPS | $23.49 |
| Free cash flow | $46.1B |
| Net cash | $22.8B |
| Total debt | $58.7B |

FY2025 segments: Family of Apps **$198.8B**, Reality Labs **$2.2B**.

### Meta Q3 FY2026 snapshot (10-Q filed 2026-10-22)

| Metric | Q3 FY2026 | Q3 FY2025 | YoY |
|---|---:|---:|---:|
| Revenue | $64.6B | $51.2B | +26.1% |
| Gross margin | 79.3% | 82.0% | -2.8 pp |
| Operating margin | 20.1% | 40.1% | -20.0 pp |
| Net income | $9.9B | $2.7B | +264.0% |
| Diluted EPS | $3.83 | $1.05 | +264.8% |

Q3 FY2026 segments: Family of Apps **$64.2B**, Reality Labs **$0.4B**.
Geography: US & Canada **$26.2B**, Europe **$14.0B**, Asia Pacific **$17.0B**, Rest of World **$7.4B**.

> **Note:** Q3 FY2025 had an extraordinary tax charge that pushed net income down to ~$2.7B;
> therefore Q3 FY2026 net income grows +264%. Operating margin is the cleaner comparison:
> 20.1% vs 40.1%, pressured by AI and Reality Labs spending.

**Market snapshot:** price **$644.41** (2026-12-10), market cap **~$1.66T**, P/E TTM **22.0x**
(FY2025 **27.4x**).
Multiples are reference values, not investment advice.

---

## Tesla dashboard

Tesla's dashboard covers FY2021–FY2025 plus Q1–Q3 FY2026. Tesla's fiscal year ends on December 31;
the latest annual report is FY2025.

### Tesla FY2025 snapshot

| Metric | FY2025 |
|---|---:|
| Revenue | $94.8B |
| Net income | $3.8B |
| Gross margin | 18.0% |
| Operating margin | 4.6% |
| Net margin | 4.0% |
| Diluted EPS | $1.08 |
| Free cash flow | $6.2B |
| Net cash | $35.7B |
| Total debt | $8.4B |

FY2025 segments: Automotive **$82.1B**, Energy Generation & Storage **$12.8B**.

### Tesla Q3 FY2026 snapshot (10-Q filed 2026-10-22)

| Metric | Q3 FY2026 | Q3 FY2025 | YoY |
|---|---:|---:|---:|
| Revenue | $28.0B | $28.1B | -0.2% |
| Gross margin | 19.6% | 17.0% | +2.6 pp |
| Operating margin | 2.6% | 6.9% | -4.3 pp |
| Net income | $0.8B | $1.4B | -42.7% |
| Diluted EPS | $0.22 | $0.39 | -43.6% |

Q3 FY2026 segments: Automotive **$25.2B**, Energy Generation & Storage **$2.9B**.
Geography: United States **$12.5B**, China **$5.2B**, Other countries **$10.3B**.

> **Note:** Tesla's P/E is very high (~381x TTM, ~322x FY2025) because earnings are depressed
> relative to a ~$1.2T market cap. Multiples are references, not recommendations. The dashboard
> separates Automotive and Energy; services and other revenue are included inside Automotive.

**Market snapshot:** price **$347.35** (2026-12-10), market cap **~$1.23T**, P/E TTM **380.8x**
(FY2025 **321.6x**).
Multiples are reference values, not investment advice.

---

## Mag7 TTM comparison

[`mag7_comparison.html`](https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html) combines the seven companies on a trailing-twelve-month
(TTM) basis and adds a qualitative layer on top of the numbers.

### What the dashboard includes

- Seven tabs: summary, comparison table, growth and margins, cash and balance, valuation, thesis
  (strengths, weaknesses, risks, opportunities) and conclusions.
- Ten charts: TTM revenue, growth vs operating margin, margins, FCF, net cash, ROE/ROIC, P/E,
  EV/EBITDA, FCF yield and Rule of 40.
- Master table with TTM revenue, quarterly growth, gross/operating/net margins, FCF, FCF margin,
  ROE, ROIC, net cash, P/E, EV/EBITDA, FCF yield and Rule of 40.
- A card per company with its short thesis and a dynamic “Read” commentary generated from the metrics.
- Cross-company conclusions plus a matrix with the main strength, weakness, risk and opportunity
  of each company.

### TTM construction

- If the latest 10-K is newer than the latest 10-Q (AAPL), the annual report is already a
  twelve-month period.
- Otherwise **TTM = latest fiscal year + current-year YTD − prior-year YTD**.
- Balance-sheet figures use the latest available quarter (or the 10-K for AAPL); market cap uses
  the committed price snapshot and diluted shares from the latest report.
- **ROIC (comparison)** = EBIT TTM × (1 − 21%) / (equity + total debt), on gross capital;
  cash is not netted so that cash-rich companies do not appear artificially inflated.
- **Net cash** = cash + short-term investments + marketable securities (current and non-current)
  − total financial debt (current + non-current + commercial paper). Strategic non-marketable
  investments and long-term equity stakes that are not marketable are excluded.
- **Rule of 40** = latest-quarter revenue growth + TTM FCF margin.
- TSLA's P/E (~381x TTM) is not directly comparable: TTM earnings are depressed relative to its
  market cap. It is shown as a reference, not as a valuation conclusion.
- GOOGL, AMZN and META include gains on investments in some periods; the comparison does not
  adjust for those extraordinary items.

### Generate the comparison

```bash
.venv/bin/python -m mag7 compare
```

Outputs `data/mag7_comparison.json` and `mag7_comparison.html`. The qualitative profiles live in
[`config/narratives.yaml`](config/narratives.yaml).

### Data quality controls

- Each annual JSON includes `validation.checks`; checks marked `"independent": false` are
  informational because they validate a derived identity, not a reported figure. Only independent
  checks determine `validation.ok`.
- The adapters declare residual values in `data_quality.derived_fields` (for example, Amazon's total
  liabilities, Tesla's total equity including redeemable NCI, or Alphabet's deferred taxes).
- Each annual JSON includes a `filings` block with the original 10-K accession and filing date for
  every fiscal year; the quarterly JSON keeps the latest 10-Q accession and document.
- Company dashboards show **P/E TTM** next to **P/E FY**, and the comparison uses TTM only.
- Net cash follows one definition across tenants: cash + short-term investments + marketable
  securities − total financial debt (current + non-current + commercial paper). Strategic
  non-marketable and long-term investments are excluded.
- Tests cover validation honesty, net-cash definitions, ROIC on gross capital, CLI dispatch, and the
  SEC contact guard. `pytest -m "not raw"` runs in CI without SEC caches.

---

## Data sources

- **Consolidated financials:** [SEC XBRL companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001045810.json)
  for CIK `0001045810` (NVIDIA CORP).
- **Latest quarter:** the Q3 FY2027 10-Q filed on 2026-12-09 (accession
  `0001045810-26-000101`, period ended 2026-10-25). The quarterly script also derives Q2 and Q3
  cash flow from the 6M and 9M year-to-date figures, because 10-Qs report cash flow cumulatively.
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

## Project structure

```
7mag-dashboard/
├── config/
│   ├── companies.yaml      Registry: 7 CIKs, fiscal calendars, segment maps
│   └── narratives.yaml     Qualitative profiles for the Mag7 comparison
├── mag7/
│   ├── cli.py              python -m mag7 list|fetch|build|compare|validate
│   ├── config.py           Company dataclass + YAML loader
│   ├── paths.py            Raw, normalized, price and build paths
│   ├── sec/
│   │   ├── client.py       curl-based SEC client, cache, UA, rate limit
│   │   └── tags.py         XBRL fact-selection helpers
│   ├── normalize/
│   │   └── periods.py      Fiscal calendars, quarter labels, 10-Q selection
│   ├── companies/
│   │   ├── base.py         Shared SEC client, fiscal and quarterly helpers
│   │   ├── price.py        Shared Nasdaq price fetcher (tenant wrappers)
│   │   ├── provenance.py   Accession/filed metadata for annual periods
│   │   ├── nvda/
│   │   │   ├── annual.py       NVDA 10-K -> data/nvda_fy.json
│   │   │   ├── quarterly.py    NVDA 10-Q -> data/nvda_quarters.json
│   │   │   └── price.py        Nasdaq close -> data/nvda_price.csv
│   │   ├── aapl/
│   │   │   ├── annual.py       AAPL 10-K -> data/aapl_fy.json
│   │   │   ├── quarterly.py    AAPL 10-Q -> data/aapl_quarters.json
│   │   │   └── price.py        Nasdaq close -> data/aapl_price.csv
│   │   ├── msft/
│   │   │   ├── annual.py       MSFT 10-K -> data/msft_fy.json
│   │   │   ├── quarterly.py    MSFT 10-Q + Q4 derived -> data/msft_quarters.json
│   │   │   └── price.py        Nasdaq close -> data/msft_price.csv
│   │   ├── googl/
│   │   │   ├── annual.py       GOOGL 10-K -> data/googl_fy.json
│   │   │   ├── quarterly.py    GOOGL 10-Q -> data/googl_quarters.json
│   │   │   └── price.py        Nasdaq close -> data/googl_price.csv
│   │   ├── amzn/
│   │   │   ├── annual.py       AMZN 10-K -> data/amzn_fy.json
│   │   │   ├── quarterly.py    AMZN 10-Q -> data/amzn_quarters.json
│   │   │   └── price.py        Nasdaq close -> data/amzn_price.csv
│   │   ├── meta/
│   │   │   ├── annual.py       META 10-K -> data/meta_fy.json
│   │   │   ├── quarterly.py    META 10-Q -> data/meta_quarters.json
│   │   │   └── price.py        Nasdaq close -> data/meta_price.csv
│   │   └── tsla/
│   │       ├── annual.py       TSLA 10-K -> data/tsla_fy.json
│   │       ├── quarterly.py    TSLA 10-Q -> data/tsla_quarters.json
│   │       └── price.py        Nasdaq close -> data/tsla_price.csv
│   ├── analytics/
│   │   ├── metrics.py      Pure ratio and formatting helpers
│   │   └── compare.py      TTM model for the seven-company comparison
│   └── render/
│       ├── nvda.py         NVIDIA-specific self-contained dashboard
│       ├── company.py      Generic multi-company dashboard (AAPL/MSFT/GOOGL/AMZN/META/TSLA)
│       └── compare.py      Mag7 TTM comparison dashboard
├── tests/
│   ├── test_golden.py      NVIDIA golden tests: JSON + hash manifest
│   ├── test_aapl.py        Apple golden tests: JSON + renderer smoke test
│   ├── test_msft.py        Microsoft golden tests + Q4 derivation
│   ├── test_googl.py       Alphabet golden tests + segment reconciliation
│   ├── test_amzn.py        Amazon golden tests
│   ├── test_meta.py        Meta golden tests
│   ├── test_tsla.py        Tesla golden tests
│   ├── test_compare.py     Mag7 TTM comparison tests
│   ├── test_html.py        HTML language, ARIA and hash-manifest checks
│   ├── golden_html.json    SHA256 manifest for generated dashboards
│   ├── test_cli.py         CLI dispatch and SEC contact guard
│   ├── test_quality.py     Validation/net-cash/ROIC invariants
│   └── test_periods.py     Fiscal-calendar tests for NVDA/AAPL/MSFT/GOOGL
├── fetch_sec_nvda.py       Legacy wrapper -> mag7.companies.nvda.annual
├── fetch_sec_nvda_quarters.py  Legacy wrapper -> mag7.companies.nvda.quarterly
├── fetch_nvda_price.py     Nasdaq close -> data/nvda_price.csv
├── nvda_dashboard.py       Legacy wrapper -> mag7.render.nvda
├── requirements.txt        Plotly 7.1.0 + PyYAML (pinned)
├── requirements-dev.txt    + pytest
├── data/
│   ├── nvda_fy.json        Normalized five-year dataset (committed)
│   ├── nvda_quarters.json  Normalized Q1–Q3 FY2027 + prior-year Q3 (committed)
│   ├── nvda_price.csv      Market price used by the valuation (committed)
│   ├── aapl_fy.json        Normalized five-year dataset (committed)
│   ├── aapl_quarters.json  Normalized Q1–Q3 FY2026 + prior-year Q3 (committed)
│   ├── aapl_price.csv      Market price used by the valuation (committed)
│   ├── msft_fy.json        Normalized five-year dataset (committed)
│   ├── msft_quarters.json  Normalized Q2 FY2026–Q1 FY2027 with derived Q4 (committed)
│   ├── msft_price.csv      Market price used by the valuation (committed)
│   ├── googl_fy.json       Normalized FY2021–FY2025 dataset (committed)
│   ├── googl_quarters.json Normalized Q1–Q3 FY2026 + prior-year Q3 (committed)
│   ├── googl_price.csv     Market price used by the valuation (committed)
│   ├── amzn_fy.json        Normalized FY2021–FY2025 dataset (committed)
│   ├── amzn_quarters.json  Normalized Q1–Q3 FY2026 + prior-year Q3 (committed)
│   ├── amzn_price.csv      Market price used by the valuation (committed)
│   ├── meta_fy.json        Normalized FY2021–FY2025 dataset (committed)
│   ├── meta_quarters.json  Normalized Q1–Q3 FY2026 + prior-year Q3 (committed)
│   ├── meta_price.csv      Market price used by the valuation (committed)
│   ├── tsla_fy.json        Normalized FY2021–FY2025 dataset (committed)
│   ├── tsla_quarters.json  Normalized Q1–Q3 FY2026 + prior-year Q3 (committed)
│   ├── tsla_price.csv      Market price used by the valuation (committed)
│   ├── mag7_comparison.json  Combined TTM metrics + qualitative profiles (committed)
│   └── raw/{NVDA,AAPL,MSFT,GOOGL,AMZN,META,TSLA}/  SEC caches (ignored)
├── docs/images/            README screenshots
├── index.html              Source landing page (committed)
├── _site/                  Pages artifact assembled by CI (ignored)
│                           generated dashboards are not versioned
├── .github/workflows/pages.yml  Build and deploy generated HTML
├── LICENSE                 MIT license for the code
├── LICENSE-CONTENT.md      CC BY 4.0 for the dashboard and documentation
├── .nojekyll               Disable Jekyll processing on GitHub Pages
├── .github/workflows/ci.yml  Non-raw tests + dashboard build
├── tools/update_golden_hashes.py  Refresh the HTML hash manifest
├── pytest.ini              Registers the `raw` marker
├── CHANGELOG.md            Release history
├── .gitignore
└── README.md
```

The data layer needs only the Python standard library plus **PyYAML**; the renderer needs
**Plotly 7.1.0** (pinned for reproducible HTML). The SEC client uses `curl` and
`xml.etree.ElementTree`; no `requests` or `pandas` required.

### Architecture boundaries

- `mag7.sec` knows nothing about a specific company: it downloads, caches and selects SEC facts.
- `mag7.normalize.periods` owns the generic fiscal calendar, quarter labels and 10-Q selection.
- `config/companies.yaml` owns CIKs, fiscal calendars, colors and segment mappings.
- `mag7.companies.base` binds the SEC client, fiscal/quarterly helpers and instance parsing
  for the six generic tenants; `nvda` keeps its custom adapter.
- `mag7.companies.{aapl,msft,googl,amzn,meta,tsla}` only own tag lists, balance-sheet quirks,
  segment calendars and company-specific derivations.
- `mag7.render.nvda` keeps the custom NVIDIA presentation; `mag7.render.company` is the generic
  renderer used by the other six tenants; `mag7.render.compare` builds the cross-company TTM view.
- `mag7.analytics.compare` owns the TTM formulas, derived ratios and the combined portfolio view.
- The legacy top-level scripts remain as thin wrappers, so existing commands and the published
  GitHub Pages build keep working.

---

## Quick start

### 1. Clone the repository

```bash
git clone https://github.com/byron92m-stack/7mag-dashboard.git
cd 7mag-dashboard
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 3. Set a real SEC contact

The SEC requires a descriptive `User-Agent` with a contact:

```bash
export SEC_USER_AGENT="Your Name your@email.com"
```

If it is not set, the client uses an offline placeholder and **refuses network downloads** with a
clear error. The SEC may reject generic addresses with HTTP 403, so define your own contact. The
client does not impersonate a browser; it sends a normal `curl` request with the declared
`User-Agent`.

### 4. Fetch and normalize a company

```bash
.venv/bin/python -m mag7 fetch NVDA --refresh
.venv/bin/python -m mag7 fetch AAPL --refresh
.venv/bin/python -m mag7 fetch MSFT --refresh
.venv/bin/python -m mag7 fetch GOOGL --refresh
.venv/bin/python -m mag7 fetch AMZN --refresh
.venv/bin/python -m mag7 fetch META --refresh
.venv/bin/python -m mag7 fetch TSLA --refresh
```

Each command downloads `companyfacts`, submissions, the five 10-K instances, the latest 10-Qs and
the latest 10-Q XBRL instance. It writes the normalized JSON (`data/nvda_*.json` or
`data/aapl_*.json`), validates accounting identities and prints a summary.

Useful variants:

```bash
.venv/bin/python -m mag7 fetch NVDA --annual-only
.venv/bin/python -m mag7 fetch AAPL --quarters-only
.venv/bin/python -m mag7 fetch MSFT --offline
.venv/bin/python -m mag7 fetch GOOGL --offline
.venv/bin/python -m mag7 fetch AMZN --offline
.venv/bin/python -m mag7 fetch META --offline
.venv/bin/python -m mag7 fetch TSLA --offline
```

### 5. Refresh the market price (optional)

```bash
.venv/bin/python -m mag7 price NVDA
.venv/bin/python -m mag7 price AAPL
.venv/bin/python -m mag7 price MSFT
.venv/bin/python -m mag7 price GOOGL
.venv/bin/python -m mag7 price AMZN
.venv/bin/python -m mag7 price META
.venv/bin/python -m mag7 price TSLA
```

This writes the committed price CSV for each company. The repository already contains snapshots, so
this step is optional; the dashboards build offline with the committed CSVs.

### 6. Generate the dashboards

```bash
.venv/bin/python -m mag7 build NVDA
.venv/bin/python -m mag7 build AAPL
.venv/bin/python -m mag7 build MSFT
.venv/bin/python -m mag7 build GOOGL
.venv/bin/python -m mag7 build AMZN
.venv/bin/python -m mag7 build META
.venv/bin/python -m mag7 build TSLA

# Build the seven-company TTM comparison
.venv/bin/python -m mag7 compare
```

Outputs: `nvda_dashboard.html`, `aapl_dashboard.html`, `msft_dashboard.html`,
`googl_dashboard.html`, `amzn_dashboard.html`, `meta_dashboard.html`, `tsla_dashboard.html` and
`mag7_comparison.html`.
The root
`index.html` links to all implemented companies and the comparison.

### 7. Validate and open them

```bash
.venv/bin/python -m mag7 validate NVDA
.venv/bin/python -m mag7 validate AAPL
.venv/bin/python -m mag7 validate MSFT
.venv/bin/python -m mag7 validate GOOGL
.venv/bin/python -m mag7 validate AMZN
.venv/bin/python -m mag7 validate META
.venv/bin/python -m mag7 validate TSLA
xdg-open index.html
```

`mag7 validate` prints the stored accounting and segment checks. On macOS/Windows, double-click the
HTML file or open it with Chrome, Edge or Firefox. It is **not** an executable; do not run it from
bash.

### 8. Run the golden tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q -m "not raw"
# or, with local SEC caches:
.venv/bin/python -m pytest -q
```

The tests compare the refactored pipeline against the committed JSON, check the seven-company TTM
model, and verify generated HTML against `tests/golden_html.json`. The manifest is updated with
`make hashes` after an intentional dashboard change.
Tests that need the ignored `data/raw` caches are marked `raw`; in a clean clone run:

```bash
.venv/bin/python -m pytest -q -m "not raw"
```

With local caches, `pytest -q` runs the full suite. For a complete local gate use:

```bash
make check   # non-raw tests + full build + tests/golden_html.json check
```

CI runs that gate plus `pip-audit` and `gitleaks`. The Pages workflow publishes the generated HTML
as an artifact.

---

## Regenerating and caching

```bash
# Use the cache when available (annual + quarterly)
.venv/bin/python -m mag7 fetch NVDA
.venv/bin/python -m mag7 fetch AAPL
.venv/bin/python -m mag7 fetch MSFT
.venv/bin/python -m mag7 fetch GOOGL
.venv/bin/python -m mag7 fetch AMZN
.venv/bin/python -m mag7 fetch META
.venv/bin/python -m mag7 fetch TSLA

# Force a fresh download
.venv/bin/python -m mag7 fetch NVDA --refresh
.venv/bin/python -m mag7 fetch AAPL --refresh
.venv/bin/python -m mag7 fetch MSFT --refresh
.venv/bin/python -m mag7 fetch GOOGL --refresh
.venv/bin/python -m mag7 fetch AMZN --refresh
.venv/bin/python -m mag7 fetch META --refresh
.venv/bin/python -m mag7 fetch TSLA --refresh

# Work without network, using data/raw/{NVDA,AAPL,MSFT,GOOGL,AMZN,META,TSLA}
.venv/bin/python -m mag7 fetch TSLA --offline

# Rebuild the HTML from the normalized JSON files
.venv/bin/python -m mag7 build NVDA
.venv/bin/python -m mag7 build AAPL
.venv/bin/python -m mag7 build MSFT
.venv/bin/python -m mag7 build GOOGL
.venv/bin/python -m mag7 build AMZN
.venv/bin/python -m mag7 build META
.venv/bin/python -m mag7 build TSLA

# Rebuild the comparison from the normalized JSON files
.venv/bin/python -m mag7 compare

# Print the stored validation checks
.venv/bin/python -m mag7 validate NVDA
.venv/bin/python -m mag7 validate AAPL
.venv/bin/python -m mag7 validate MSFT
.venv/bin/python -m mag7 validate GOOGL
.venv/bin/python -m mag7 validate AMZN
.venv/bin/python -m mag7 validate META
.venv/bin/python -m mag7 validate TSLA
```

The large caches (`companyfacts`, 10-K/10-Q instances and filing indexes) live in
`data/raw/{NVDA,AAPL,MSFT,GOOGL,AMZN,META,TSLA}/` and are ignored by git. The small normalized datasets
(`data/*_fy.json`, `data/*_quarters.json`) and price CSVs are committed, so the dashboards can be
rebuilt without redownloading anything.

The historical commands `python fetch_sec_nvda.py`, `python fetch_sec_nvda_quarters.py` and
`python nvda_dashboard.py` still work as wrappers around the package.

---

## Quarterly update runbook

For a new 10-Q/10-K:

```bash
export SEC_USER_AGENT="Your Name your@email.com"
make update TICKER=AAPL
```

`make update` forces a fresh SEC download, validates the tenant, rebuilds all dashboards and the
comparison, refreshes `tests/golden_html.json`, and runs the full test suite. Review the data diff
before committing:

```bash
git diff -- data/ tests/golden_html.json
```

The scheduled **SEC data refresh** workflow (monthly, plus manual dispatch) runs the same pipeline
for all seven companies and opens a `data/sec-refresh` pull request when something changed. It needs
the repository secret `SEC_USER_AGENT`; without it the workflow fails with a clear message.

---

## Optional exact market capitalization

Create `data/nvda_market_cap.csv` to override the SEC public float:

```csv
fiscal_year,market_cap_usd
FY2022,600000000000
FY2023,480000000000
FY2024,1500000000000
FY2025,3000000000000
FY2026,4500000000000
```

The CSV must contain **all five fiscal years**. A partial file is rejected with a clear error, so
the script can never silently mix CSV and SEC values. If the file exists, it is used and reported as
the source; otherwise the script uses `EntityPublicFloat (SEC, fiscal Q2 end)`. The same mechanism
works for Apple with `data/aapl_market_cap.csv` and for Microsoft with
`data/msft_market_cap.csv`.

---

## Methodology

### WACC

- Risk-free rate: **4.5%**
- Market risk premium: **5.5%**
- Beta: **1.7**
- Cost of equity: `Ke = 4.5% + 1.7 × 5.5% = 13.85%`
- Tax rate: **21%**
- Cost of debt: interest expense / average debt × (1 − 21%)
- Weights: market capitalization and financial debt

The WACC weights use `EntityPublicFloat` (or the optional market-cap CSV); the Valuation tab uses
the current market price. At NVIDIA's debt level the difference is immaterial (D/V below 1%).

### EVA and ROIC

- `NOPAT = EBIT × (1 − 21%)`
- `Invested capital = equity + debt − cash and marketable securities`
- `ROIC = NOPAT / invested capital`
- `EVA = NOPAT − WACC × invested capital`
- `Spread = ROIC − WACC`

Because cash and marketable securities are subtracted, ROIC can exceed 100% in years with a large
cash pile. This is intentional in the NVIDIA EVA model. The Mag7 comparison uses gross capital
(equity + total debt) instead, so its ROIC is not directly comparable with the NVIDIA EVA ROIC.

### Altman Z-Score

The dashboard reports the Z-Score using **book equity** (conservative) and **market capitalization**.
The original model is calibrated for manufacturers; NVIDIA is asset-light and its market cap is far
above book value, so the market-based Z is not very informative.

### Segment revenue

Segment revenue is read from each 10-K XBRL instance. The script maps the `ProductOrServiceAxis`
members to:

- Data Center
- Gaming
- Professional Visualization
- Automotive
- OEM & Other

It validates that the segments sum to total revenue each year. If a member disappears from a future
filing, the script reports a warning instead of silently inventing a value.

### Split normalization

NVIDIA executed a **10-for-1 stock split** in June 2024. `companyfacts` mixes pre-split and
post-split share counts. The script normalizes shares and diluted EPS to the post-split basis and
adds a data warning to the dashboard.

### FY2027 forecast

The base case is illustrative, not analyst consensus:

- Revenue growth: **+18.0%**
- Gross margin: **71.5%**
- Operating expenses: **+18.0%**
- D&A: **+15.0%**
- Interest expense: **USD 300M**
- Tax rate: **21%**
- Capex: **USD 8.0B**
- Dividends: **USD 1.0B**
- Buybacks: **USD 40.0B**
- Debt: stable at **USD 8.5B**

Adjust the constants in `nvda_dashboard.py` (`G_REV`, `GM_TARGET`, `OPEX_GROWTH`, etc.) to test
other scenarios.

### Valuation

The **Valuation** tab combines three views:

- **Relative valuation:** 35–45x P/E, 30–40x EV/EBITDA and 40–50x P/FCF. The fair value range is
  **$165.25–$220.50** and the base is **$194.21** (40x P/E and 35x EV/EBITDA).
- **Conservative FCFF DCF:** 10-year explicit forecast with revenue growth fading from 18% to 3%,
  EBIT margin fading from 58% to 50%, 21% tax, D&A 1.5% of revenue, capex 3.0%, ΔNWC 12% of ΔRevenue,
  and a 13.8% WACC. Bear/base/bull values are **$35.26 / $52.22 / $76.18** per share. This is a
  downside anchor, not the primary target.
- **Reverse DCF:** at a 13.8% WACC, the current $132.91 price requires about **11.5% perpetual
  terminal growth**; at 3.0% terminal growth, it requires about a **7.2% WACC**. Both are aggressive.

At the 2026-12-09 close of **$132.91**, the model verdict is **undervalued** on the relative
multiples: the price offers about **46.1% upside** to the $194.21 fair value base and sits below the
$165.25–$220.50 relative range, but it remains above the conservative DCF anchor. The base is the
central fair value; the low end of the range is the margin-of-safety reference. The dashboard shows
the football-field chart, DCF scenarios, relative multiples and reverse-DCF table. These are
model-implied values, not investment advice.

### Units

- Tables: **USD millions**
- Charts: **USD billions ($B)**
- Ratios: multiples (`x`), percentages (`%`) or days

---

## Validation

`fetch_sec_nvda.py` runs these twelve checks before writing the dataset:

- Five complete fiscal years for the key series.
- `Assets = Liabilities + Equity`.
- `Gross profit = Revenue − Cost of revenue`.
- Segment revenue sums to total revenue.
- `CFO + CFI + CFF = Change in cash`.
- Other current and non-current assets are non-negative.
- Non-current asset components reconcile (operating leases + deferred tax + other assets, with
  non-marketable equity separate where applicable).
- Current liabilities reconcile (accounts payable + accrued liabilities + current debt).
- Non-current liability components reconcile (debt + operating leases + other long-term liabilities).
- Financial debt tags (current and non-current) are present.
- Interest expense is present.
- Market capitalization is available.

The result is stored in `data/nvda_fy.json` under `validation`:

```json
{
  "ok": true,
  "checks": [...],
  "warnings": [...]
}
```

The dashboard shows a warning banner if validation fails and lists data warnings in the
**Financial Statements** tab.

### Rendering verification

The dashboard was tested with Chrome headless and the network blocked:

```bash
google-chrome --headless=new --no-sandbox --disable-gpu \
  --host-resolver-rules="MAP * ~NOTFOUND" \
  --virtual-time-budget=15000 --dump-dom \
  "file://$PWD/nvda_dashboard.html" \
  > /tmp/nvda_dom.html
```

Expected result: NVDA has 17 Plotly containers (`chart1`–`chart16` plus `chart4b`); AAPL and AMZN
have 8 (`chart1`–`chart8`); MSFT, GOOGL, META and TSLA each have 7 (`chart1`–`chart7`, because they
have no product-platform chart). The comparison uses 10 charts across 7 tabs and mounts them lazily,
so its summary tab should show 4 Plotly containers on load and the other tabs mount on demand.
There should be no JavaScript errors and no external `<script src>` or `<link href>` resources.
The generic renderer can be checked the same way:

```bash
google-chrome --headless=new --no-sandbox --disable-gpu \
  --host-resolver-rules="MAP * ~NOTFOUND" \
  --virtual-time-budget=15000 --dump-dom \
  "file://$PWD/aapl_dashboard.html" \
  > /tmp/aapl_dom.html
```

---

## Publishing the dashboard

The dashboards are static, self-contained HTML files. Any static host can serve them; no server-side
runtime is needed. `index.html` is committed; the eight dashboard HTML files are generated by
`make build` and are **not versioned**. GitHub Actions builds them and deploys the resulting
artifact to Pages.

### Option A — GitHub Pages (recommended)

GitHub Pages is free for public repositories and is the natural choice for this project.

1. Create a **public** repository on GitHub named `7mag-dashboard` (do not initialize it with a
   README, because this repository already has one).
2. Add the remote and push:

   ```bash
   git remote add origin https://github.com/byron92m-stack/7mag-dashboard.git
   git push -u origin main
   ```

   Use your GitHub username and a **personal access token** as the password. Never commit the token.

3. In the repository, open **Settings → Pages**.
4. Under **Build and deployment**, choose **GitHub Actions**.
5. Push to `main` or run the **Deploy Pages** workflow manually.
6. Wait for the workflow. The dashboard will be at:

   ```
   https://byron92m-stack.github.io/7mag-dashboard/
   ```

   The workflow runs `make build`, copies `index.html` and the generated dashboards into `_site/`,
   uploads the artifact and deploys it. Generated HTML stays out of git.

**Important:** GitHub Pages sites are public. NVIDIA's data is public SEC data, so this is fine for
this project. Do not use GitHub Pages for confidential company data.

### Option B — Netlify Drop (fastest, no git)

1. Open <https://app.netlify.com/drop>.
2. Run `make build`, then drag `index.html`, `.nojekyll` and the eight generated HTML files into
   the page.
3. Netlify returns a public URL immediately.
4. Create a free account to keep the site and rename it.

This is the quickest way to share the dashboard without using GitHub. Updates require uploading
the new HTML again.

### Option C — Cloudflare Pages

1. Push the repository to GitHub (steps A1–A2).
2. In Cloudflare Pages, connect the repository.
3. Framework preset: **None**.
4. Build command: `make build`.
5. Output directory: `/` (the repository root; generated HTML is created there).
6. Deploy.

Cloudflare Pages is free for static sites. If you need restricted access, **Cloudflare Access**
(free tier, up to 50 users) can require an email login. This is the best option if you later want a
private link.

### Option D — Vercel

1. Import the GitHub repository into Vercel.
2. Framework preset: **Other**.
3. Build command: `make build`.
4. Output directory: `.`.
5. Deploy.

Vercel's free Hobby plan is fine for a public dashboard. Password protection is a paid feature.

### Public vs. private

| Host | Cost | Access control |
|---|---|---|
| GitHub Pages | Free | Public only (unless Enterprise) |
| Netlify | Free tier | Public; password protection is paid |
| Cloudflare Pages | Free tier | Public; Cloudflare Access free up to 50 users |
| Vercel | Free Hobby | Public; password protection is paid |

For this NVIDIA dashboard, public hosting is reasonable because all data comes from public SEC
filings. If you reuse the template for private company data, use Cloudflare Access, Netlify password
protection, or share the HTML file directly instead of publishing it.

### Custom domain

All four hosts support a custom domain. Add the domain in the host's dashboard and create the
requested `CNAME`/`A` records at your DNS provider. GitHub Pages can also use a `CNAME` file in the
repository root.

---

## Customization

- **Language:** all dashboards and code are in English. The NVDA renderer no longer needs a
  translation layer.
- **NVDA forecast assumptions:** `G_REV`, `GM_TARGET`, `OPEX_GROWTH`, `DA_GROWTH`, `INTEREST_27`,
  `CAPEX_27`, `DIV_27`, `BUYBACK_27` in `mag7/render/nvda.py`.
- **Theme:** NVIDIA colors live in `mag7/render/nvda.py`; the generic renderer reads
  `company.colors` from `config/companies.yaml`.
- **Generic renderer:** `mag7/render/company.py` is shared by AAPL, MSFT, GOOGL, AMZN, META and
  TSLA. The cross-company view lives in `mag7/render/compare.py` and `mag7/analytics/compare.py`.
  Add a company adapter under `mag7/companies/<ticker>/` and wire it in `mag7/cli.py`.
- **Segment mappings:** edit `config/companies.yaml` (`annual_segments` and `quarterly`) instead of
  touching the normalization code.
- **Data refresh:** run `python -m mag7 fetch <TICKER> --refresh`, then
  `python -m mag7 build <TICKER>`.

---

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
  not calculate WACC/EVA for AAPL. Its valuation tab uses reference P/E, EV/EBITDA and FCF-yield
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
- The valuation uses the committed price snapshots (`data/nvda_price.csv`, `data/aapl_price.csv`).
  Refresh them manually with `python -m mag7 price NVDA` / `python -m mag7 price AAPL`; the
  dashboards do not fetch live prices at render time.
- `fetch_nvda_price.py` fails loudly if Nasdaq changes its timestamp format; update the parser if
  that happens rather than silently stamping today's date.
- Relative multiples are reference ranges, not live peer medians. The DCF is deliberately
  conservative and highly sensitive to WACC, terminal growth and margin assumptions.
- The dashboard is an analytical tool, **not investment advice**.

---

## License

- **Code** (Python scripts): MIT License, see [`LICENSE`](LICENSE).
- **Dashboard, README and other content**: Creative Commons Attribution 4.0 International
  (CC BY 4.0), see [`LICENSE-CONTENT.md`](LICENSE-CONTENT.md).
- **Data**: SEC filings and XBRL data are public. NVIDIA and the NVIDIA logo are trademarks of
  NVIDIA Corporation; this project is independent and not affiliated with NVIDIA.

---

## Author

**byron92m-stack**  
GitHub: <https://github.com/byron92m-stack>

Data: U.S. Securities and Exchange Commission (SEC) XBRL. NVIDIA and the NVIDIA logo are trademarks
of NVIDIA Corporation. This project is an independent analysis and is not affiliated with NVIDIA.
