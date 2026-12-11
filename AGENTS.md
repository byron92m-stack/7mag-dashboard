# AGENTS.md

Operational guide for coding agents. Human documentation lives in `README.md`; do not duplicate it here.

## Project

- Repo root: this checkout (run `git rev-parse --show-toplevel`).
- Live site: `https://byron92m-stack.github.io/7mag-dashboard/`.
- Stack: Python 3, Plotly, PyYAML, pytest, static HTML on GitHub Pages.
- Language: English only in code, comments, docs, UI, validation messages and commits.

## Read first

- `README.md` — portfolio entry point and five-minute tour.
- `docs/` — company snapshots, data sources, architecture, methodology and operations.
- `CHANGELOG.md` — release history.
- `SECURITY.md` — vulnerability reporting and security model.
- `docs/audit/` — internal audit report, threat model and release checklist.
- `config/companies.yaml` — company registry, balance rows, segment/geography mappings.
- `.github/workflows/ci.yml` — required checks.

## Commands

```bash
make test                 # pytest -m "not raw" (no SEC caches needed)
make test-full            # full suite (requires data/raw)
make build                # rebuild all dashboards + comparison
make compare              # rebuild the Mag7 comparison only
make validate             # stored validation checks for all companies
make hashes               # update tests/golden_html.json after an intentional UI change
make check                # tests + build + hash verification (local gate)
make update TICKER=AAPL  # fetch --refresh + validate + rebuild + hashes + tests
```

Canonical data refresh:

```bash
export SEC_USER_AGENT="Your Name your@email.com"   # required for network
.venv/bin/python -m mag7 fetch <TICKER> --refresh
.venv/bin/python -m mag7 build <TICKER>
```

## Non-negotiables

- Never hand-edit generated `*_dashboard.html` or `mag7_comparison.html`; rebuild them.
- Generated HTML is not versioned; `pages.yml` builds and deploys `_site/` as a Pages artifact.
- Keep committed JSON deterministic: no `date.today()` or timestamps in generated artifacts.
- Keep comparison and company dashboards consistent: P/E (TTM), net-cash definition, ROIC basis and TTM windows.
- Do not change metric definitions or fiscal logic without updating the relevant `README.md` section and tests.
- Never commit `data/raw/`, secrets or personal data.
- Network SEC downloads require `SEC_USER_AGENT`; use `--offline` when caches are present.
The scheduled `SEC data refresh` workflow needs the `SEC_USER_AGENT` repository secret.
- Do not mix data updates with structural refactors in the same change.
- Do not rewrite git history or force-push.
- Preserve the deployed URLs and the root `index.html` links.

## Change workflow

1. Change the adapter/config or renderer.
2. Regenerate normalized JSON: `mag7 fetch <TICKER> --offline`.
3. Rebuild: `make build` (or `make compare`).
4. Run `make test-full`; run `make test` for a cache-free check.
5. Update `README.md`, `CHANGELOG.md` and the version when behavior changes.
6. Verify `git diff --check`, CI and the live SHA for changed HTML.

## Definition of done

- Tests pass and the working tree is clean after build.
- Dashboards rebuild deterministically and match `tests/golden_html.json`.
- No Spanish, PII or secrets in tracked files or generated HTML.
- CI is green and changed live HTML matches the local SHA256.
- Affected companies, metrics and data diffs are listed in the final summary.

## Known debt (do not “fix” opportunistically)

- Annual/quarterly adapters still contain company-specific builders; `price.py` is shared.
- Generated HTML is not versioned; Pages deploys from an Actions artifact.

Address these only in a dedicated refactor with its own tests and audit.
