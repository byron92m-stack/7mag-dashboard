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
- **Financial analysis:** TTM windows, margins, FCF, ROIC (EVA, net capital) and ROIC (comparison, gross capital),
  Rule of 40, relative valuation, DCF and reverse DCF. Third-party forward P/E, 5Y median P/E and
  YTD price return are shown separately from the SEC-reported figures.
- **Software engineering:** typed Python, shared adapter base, golden tests, hash manifests and CI.
- **Security and operations:** no PII or secrets, declared SEC contact, `pip-audit`, `gitleaks`,
  and GitHub Pages deployed from a build artifact.

## Five-minute tour

1. Open the [landing page](https://byron92m-stack.github.io/7mag-dashboard/) and pick a company.
2. Compare all seven in the [TTM view](https://byron92m-stack.github.io/7mag-dashboard/mag7_comparison.html).
3. In the comparison, open **Comparison table**, **Cash and balance sheet** and **Conclusions**.
4. Read the [architecture](docs/architecture.md), [data sources](docs/data-sources.md) and [validation](docs/methodology.md#validation).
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

- **Version:** 1.1.0
- **Scope:** 7 companies + Mag7 TTM comparison
- **Tests:** 127 total; 113 run without SEC caches
- **Language:** English-only UI and code
- **Data:** latest available 10-K/10-Q per company; prices, consensus EPS and historical closes are third-party Nasdaq snapshots, not real time
- **Deployment:** GitHub Pages from an Actions artifact
- **Not investment advice**

## Repository map

| Path | What lives there |
|---|---|
| `mag7/companies/` | Company adapters, shared SEC/fiscal base, Nasdaq prices |
| `mag7/analytics/` | Canonical metrics, EVA/DCF/Altman models and the TTM comparison model |
| `mag7/render/` | Plotly renderers: NVDA custom, generic company, Mag7 comparison |
| `config/` | Company registry, balance rows, segment maps and narratives |
| `tests/` | Golden JSON, formula/edge cases, HTML language/ARIA and hash manifest |
| `.github/workflows/` | CI, Pages artifact deployment and scheduled SEC refresh |
| `tools/` | Golden hash manifest updater |

## Documentation

| Document | Contents |
|---|---|
| [Company dashboards](docs/companies.md) | Snapshots, TTM comparison, segments and geography |
| [Data sources](docs/data-sources.md) | SEC endpoints, fiscal years, accession and provenance |
| [Architecture](docs/architecture.md) | Module map, boundaries and repository layout |
| [Getting started](docs/getting-started.md) | Setup, fetch, build, validation and update runbook |
| [Methodology and validation](docs/methodology.md) | WACC, EVA, Altman, segments, splits, DCF and checks |
| [Publishing and customization](docs/operations.md) | Pages artifact, other hosts, themes and assumptions |
| [Glossary](GLOSSARY.md) | Canonical metric names and period definitions |
| [ADRs](docs/adr/) | Two ROIC bases and TTM-primary decisions |
| [Internal audit](docs/audit/) | Scope, threat model, evidence, findings and release checklist |
| [Security policy](SECURITY.md) | Supported versions and private vulnerability reporting |
| [Limitations](docs/limitations.md) | Data caveats, model limits and non-advice notice |

> The README is the entry point; each document contains the detailed reference.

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

## Inside each dashboard

| Area | What you get |
|---|---|
| Financial statements | Five-year income statement, balance sheet and cash-flow statement |
| Latest quarter | Income statement, balance sheet, cash flow, margins and YoY comparison |
| Segments and geography | Company-specific revenue mix, validated against consolidated totals |
| Ratios and returns | Margins, ROE, ROA, ROIC (EVA, net capital) and ROIC (comparison, gross capital), liquidity, leverage and efficiency |
| Valuation | Market cap, P/E (TTM), EV/EBITDA (TTM), FCF yield (TTM), a valuation range and third-party market estimates (forward P/E, 5Y median P/E, YTD) |
| Thesis | Strengths, weaknesses, risks and opportunities per company |
| Comparison | TTM ranking, Rule of 40, net cash, ROIC (comparison, gross capital) and a conclusion matrix |

## Quick start

```bash
git clone https://github.com/byron92m-stack/7mag-dashboard.git
cd 7mag-dashboard
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
make test
make build
xdg-open index.html
```

Full setup, SEC fetch, validation and the quarterly update runbook: [Getting started](docs/getting-started.md).

## Quality gates

| Command | What it checks |
|---|---|
| `make test` | 113 tests without SEC caches |
| `make test-full` | 127 tests including SEC extraction |
| `make check` | Tests + full build + `tests/golden_html.json` |
| CI | Tests, `pip-audit`, gitleaks, build and hash check |
| Deploy Pages | `make check` then publishes `_site/` as an artifact |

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
