# Architecture and project structure

Module map, boundaries and repository layout. Back to [README](../README.md).

## Project structure

```
7mag-dashboard/
├── config/
│   ├── companies.yaml      Registry: 7 CIKs, fiscal calendars, segment maps
│   └── narratives.yaml     Qualitative profiles for the Mag7 comparison
├── mag7/
│   ├── cli.py              python -m mag7 list|fetch|build|price|market|compare|validate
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
│   │   ├── market.py       Consensus EPS and historical price snapshot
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
│   │   ├── company_metrics.py  Canonical TTM/valuation metrics
│   │   ├── market_metrics.py  Third-party forward P/E, median P/E and YTD
│   │   ├── eva.py          EVA, WACC and net-capital ROIC model
│   │   ├── dcf.py          DCF scenarios and reverse DCF solvers
│   │   ├── altman.py       Altman Z-Score model
│   │   └── compare.py      TTM model for the seven-company comparison
│   ├── sec/
│   │   └── xml.py          Safe XML parsing for SEC instances
│   └── render/
│       ├── nvda.py         NVIDIA-specific self-contained dashboard
│       ├── company.py      Generic multi-company dashboard (AAPL/MSFT/GOOGL/AMZN/META/TSLA)
│       ├── market.py       Shared third-party market estimates table helpers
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
│   ├── test_company_metrics.py  Canonical metric tests
│   ├── test_nvda_models.py  EVA/DCF/Altman unit and NVDA regression tests
│   ├── test_market_metrics.py  Market metric and snapshot tests
│   ├── test_security.py    XSS, XML guard and cache-path security tests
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
- `mag7.analytics.company_metrics` owns TTM period selection via `ttm_from_reports`; renderers
  must not reimplement the FY + current YTD − prior YTD rule.
- `mag7.analytics.eva`, `dcf` and `altman` own the reusable valuation models; `render.nvda` only
  maps normalized data into their inputs and renders the results.
- `mag7.analytics.compare` owns the comparison model, derived ratios and the combined portfolio view.
- The legacy top-level scripts remain as thin wrappers, so existing commands and the published
  GitHub Pages build keep working.

---
