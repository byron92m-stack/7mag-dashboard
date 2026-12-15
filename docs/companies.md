# Company dashboards

Detailed snapshots for each tenant and the Mag7 TTM comparison. Back to [README](../README.md).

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

The registry lives in [`config/companies.yaml`](../config/companies.yaml). Adding a company means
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
| **Overview** | Revenue vs net income, margins, debt vs equity vs cash, EVA and ROIC (EVA, net capital) vs WACC |
| **Q3 FY2027** | Latest 10-Q: quarterly income statement, balance sheet, cash flow, margins, segments and geography |
| **Financial Statements** | Five-year income statement, balance sheet, and validated non-current components |
| **Cash Flow** | CFO, CFI, CFF, free cash flow, capex, buybacks and dividends |
| **Ratios** | Liquidity, solvency, profitability and efficiency ratios |
| **Segments** | Revenue by market: Data Center, Gaming, Professional Visualization, Automotive, OEM & Other |
| **WACC / EVA** | Cost of capital, economic value added, ROIC (EVA, net capital) and spread |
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
| ROIC (EVA, net capital) | 99.8% |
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
| P/E (TTM) | 14.2x |
| P/E (FY) | 27.1x |
| EV/EBITDA (FY) | 23.7x |
| P/FCF (FY) | 33.3x |
| DCF base (FY2026 actual, conservative) | $52.22 |

The dashboard reads `data/nvda_price.csv`. Refresh the price with
`.venv/bin/python fetch_nvda_price.py`; the committed CSV keeps the HTML build offline and
reproducible. The valuation is model-based, not investment advice.

---

## Apple dashboard

Apple's dashboard is rendered by the generic multi-company renderer
([`mag7/render/company.py`](../mag7/render/company.py)) and covers FY2022–FY2026 plus the latest three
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

**Market snapshot:** price **$350.39** (2026-12-10), market cap **~$5.16T**, P/E (FY) **39.0x**,
FCF yield (TTM) **2.6%**. Multiples are reference values, not investment advice.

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

**Market snapshot:** price **$459.48** (2026-12-10), market cap **~$3.42T**, P/E (TTM) **24.0x**
(FY2026 **25.6x**), FCF yield (TTM) **2.0%**. Multiples are reference values, not investment advice.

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

**Market snapshot:** price **$272.42** (2026-12-10), market cap **~$3.37T**, P/E (TTM) **14.3x**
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

**Market snapshot:** price **$249.69** (2026-12-10), market cap **~$2.73T**, P/E (TTM) **20.2x**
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

**Market snapshot:** price **$644.41** (2026-12-10), market cap **~$1.66T**, P/E (TTM) **22.0x**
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

> **Note:** Tesla's P/E is very high (~382x TTM, ~322x FY2025) because earnings are depressed
> relative to a ~$1.2T market cap. Multiples are references, not recommendations. The dashboard
> separates Automotive and Energy; services and other revenue are included inside Automotive.

**Market snapshot:** price **$347.35** (2026-12-10), market cap **~$1.23T**, P/E (TTM) **382.2x**
(FY2025 **321.6x**).
Multiples are reference values, not investment advice.

---

## Mag7 TTM comparison

[`mag7_comparison.html`](https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html) combines the seven companies on a trailing-twelve-month
(TTM) basis and adds a qualitative layer on top of the numbers.

### What the dashboard includes

- Seven tabs: summary, comparison table, growth and margins, cash and balance, valuation, thesis
  (strengths, weaknesses, risks, opportunities) and conclusions.
- Ten charts: TTM revenue, growth vs operating margin, margins, FCF, net cash, ROE/ROIC (comparison, gross capital), P/E (TTM),
  EV/EBITDA (TTM), FCF yield (TTM) and Rule of 40.
- Master table with TTM revenue, quarterly growth, gross/operating/net margins, FCF, FCF margin,
  ROE, ROIC (comparison, gross capital), net cash, P/E (TTM), EV/EBITDA (TTM), FCF yield (TTM) and Rule of 40.
- A “Market estimates (third-party)” table with Forward P/E, Forward FY, 5Y median P/E, YTD price
  return and price as-of date, sourced from Nasdaq and kept separate from SEC-reported metrics.
- A card per company with its short thesis and a dynamic “Read” commentary generated from the metrics.
- Cross-company conclusions plus a matrix with the main strength, weakness, risk and opportunity
  of each company.

### TTM construction

- If the latest 10-K is newer than the latest 10-Q (AAPL), the annual report is already a
  twelve-month period.
- Otherwise **TTM = latest fiscal year + current-year YTD − prior-year YTD**.
- Balance-sheet figures use the latest available quarter (or the 10-K for AAPL); market cap uses
  the committed price snapshot and diluted shares from the latest report.
- **ROIC (comparison, gross capital)** = EBIT TTM × (1 − 21%) / (equity + total debt), on gross capital;
  cash is not netted so that cash-rich companies do not appear artificially inflated.
- **Net cash** = cash + short-term investments + marketable securities (current and non-current)
  − total financial debt (current + non-current + commercial paper). Strategic non-marketable
  investments and long-term equity stakes that are not marketable are excluded.
- **Rule of 40** = latest-quarter revenue growth + TTM FCF margin.
- TSLA's P/E (~382x TTM) is not directly comparable: TTM earnings are depressed relative to its
  market cap. It is shown as a reference, not as a valuation conclusion.
- GOOGL, AMZN and META include gains on investments in some periods; the comparison does not
  adjust for those extraordinary items.

### Generate the comparison

```bash
.venv/bin/python -m mag7 compare
```

Outputs `data/mag7_comparison.json` and `mag7_comparison.html`. The qualitative profiles live in
[`config/narratives.yaml`](../config/narratives.yaml).

### Data quality controls

- Each annual JSON includes `validation.checks`; checks marked `"independent": false` are
  informational because they validate a derived identity, not a reported figure. Only independent
  checks determine `validation.ok`.
- The adapters declare residual values in `data_quality.derived_fields` (for example, Amazon's total
  liabilities, Tesla's total equity including redeemable NCI, or Alphabet's deferred taxes).
- Each annual JSON includes a `filings` block with the original 10-K accession and filing date for
  every fiscal year; the quarterly JSON keeps the latest 10-Q accession and document.
- Company dashboards and the comparison show **P/E (TTM)** when a newer 10-Q exists and **P/E (FY)** when the latest 10-K is the newest report; EV/EBITDA and FCF yield keep the FY value as a secondary reference.
- Net cash follows one definition across tenants: cash + short-term investments + marketable
  securities − total financial debt (current + non-current + commercial paper). Strategic
  non-marketable and long-term investments are excluded.
- Tests cover validation honesty, net-cash definitions, ROIC (comparison, gross capital), CLI dispatch, and the
  SEC contact guard. `pytest -m "not raw"` runs in CI without SEC caches.

---
