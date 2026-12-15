# Getting started

Setup, SEC fetch, build, validation, quarterly update and market-cap overrides. Back to [README](../README.md).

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

`make update` forces a fresh SEC download, refreshes the third-party market snapshot, validates the
tenant, rebuilds all dashboards and the comparison, refreshes `tests/golden_html.json`, and runs the
full test suite. Run `make price` first if you also want a fresh close, then `make market`. Review
the data diff before committing:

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
