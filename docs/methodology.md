# Methodology and validation

WACC, EVA, Altman, segments, splits, valuation and accounting checks. Back to [README](../README.md).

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

### EVA and ROIC (EVA, net capital)

- `NOPAT = EBIT × (1 − 21%)`
- `Invested capital = equity + debt − cash and marketable securities`
- `ROIC (EVA, net capital) = NOPAT / invested capital`
- `EVA = NOPAT − WACC × invested capital`
- `Spread = ROIC (EVA, net capital) − WACC`

Because cash and marketable securities are subtracted, ROIC (EVA, net capital) can exceed 100% in years with a large
cash pile. This is intentional in the NVIDIA EVA model. The Mag7 comparison uses gross capital
(equity + total debt) instead, so its ROIC (comparison, gross capital) is not directly comparable with the NVIDIA EVA ROIC.

### DCF

The NVIDIA DCF projects revenue and FCFF for ten years from **FY2026 actual revenue**, using the
Bear/Base/Bull growth and margin vectors in `mag7.analytics.dcf`. FY2027E is not used as the
starting point because the first DCF year already applies a growth rate; using the forecast would
double count the projected year. Each year uses:

- `NOPAT = revenue × operating margin × (1 − 21%)`
- `FCFF = NOPAT + D&A − capex − Δworking capital`
- `D&A = revenue × 1.5%`, `capex = revenue × 3%`, `Δworking capital = revenue change × 12%`
- `Terminal value = FCFF × (1 + g) / (WACC − g)`
- `Value per share = (PV of FCFF + net cash) / diluted shares`

The reverse solvers return the terminal growth or WACC implied by the current price on the same
FY2026 actual base. A non-positive share count returns no per-share value, and an invalid target
returns no implied rate.

### Altman Z-Score

`Z = 1.2 × (working capital / total assets) + 1.4 × (retained earnings / total assets)
+ 3.3 × (EBIT / total assets) + 0.6 × (equity / total liabilities) + 1.0 × (revenue / total assets)`

The dashboard reports the Z-Score using **book equity** (conservative) and **EntityPublicFloat**
(the latest market value in the dataset, from the second fiscal quarter). The original model is
calibrated for manufacturers; NVIDIA is asset-light and its market cap is far above book value, so
the market-based Z is not very informative.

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

- **Relative valuation:** 35–45x P/E (FY), 30–40x EV/EBITDA (FY) and 40–50x P/FCF. The fair value range is
  **$165.25–$220.50** and the base is **$194.21** (40x P/E (FY) and 35x EV/EBITDA (FY)).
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

### Market estimates (third-party)

These metrics use Nasdaq market data, not SEC XBRL, and are shown in a separate table:

- **Forward P/E** = current price / consensus EPS for the next unreported fiscal year. The
  fiscal-year label, number of analysts and source are stored; consensus is not company guidance
  and can differ across providers.
- **5Y median P/E** = median of `fiscal-year-end split-adjusted close / diluted EPS` for the last
  five fiscal years. Non-positive EPS/P/E years are excluded from the median, and the dashboard
  shows how many years were used. Prices use the last trading day on or before the fiscal-year end.
- **YTD price return** = current price / prior calendar-year-end close − 1, in percent. It is a
  price return and excludes dividends.

`price_as_of` is the date of the committed price snapshot; `fetched_at` is the date the market
snapshot was refreshed. These metrics do not enter the SEC-reported TTM/FY tables or the DCF.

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
