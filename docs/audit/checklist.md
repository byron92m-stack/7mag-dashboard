# Release audit checklist

Copy this checklist into the release PR or the audit report. Run it from a clean checkout of the
commit being released.

## Metadata

- [ ] Release version and tag recorded.
- [ ] Audited commit SHA recorded.
- [ ] Audit date and auditor recorded.
- [ ] Working tree clean (`git status --short` empty).

## Quality

- [ ] `make check` passes.
- [ ] `pytest -q` passes.
- [ ] `pytest -q -m "not raw"` passes.
- [ ] `tests/golden_html.json` matches all generated dashboards.
- [ ] New or changed formulas have independent worked examples, not only round-trips.
- [ ] `README.md`, `CHANGELOG.md` and the relevant docs are updated.
- [ ] No Spanish, PII or secrets in tracked files or generated HTML.
- [ ] Data updates are separated from structural refactors.

## Security

- [ ] `pip-audit -r requirements.txt` reports no known vulnerabilities.
- [ ] `gitleaks detect --source . --redact --no-banner` passes.
- [ ] No new secrets, tokens or personal data in the diff.
- [ ] Runtime dependencies remain pinned; `pip-audit` is pinned.
- [ ] GitHub Actions remain pinned by commit SHA.
- [ ] Workflow permissions are still least-privilege; CI is read-only.
- [ ] Downloaded binaries are checksum-verified (gitleaks).
- [ ] Branch protection requires the `CI` check and review (verify in repository settings).
- [ ] Dependency and workflow changes were reviewed explicitly; Dependabot is enabled.
- [ ] XSS regression tests pass with synthetic payloads.
- [ ] Dynamic strings are escaped in tables, KPIs and inline Plotly JSON.
- [ ] SEC XML rejects DTD/entities and oversized documents.
- [ ] SEC cache paths are sanitised.

## Deployment

- [ ] `CI` workflow is green for the audited commit.
- [ ] `Deploy Pages` workflow is green for the audited commit.
- [ ] Every changed published HTML file matches its local SHA256.
- [ ] Open issues and pull requests are triaged or intentionally empty.
- [ ] The live URL and navigation still work.

## Models and data

- [ ] Stored validation checks pass for every company.
- [ ] Metric definitions and labels still follow `GLOSSARY.md` and the ADRs.
- [ ] Known data caveats are in `docs/limitations.md`.
- [ ] Model assumptions (WACC, EVA, DCF, Altman) are documented.
- [ ] Filing spot-checks were done when adapters or data changed.

## Accessibility and content

- [ ] No regression in language and ARIA assertions.
- [ ] Chart titles and table headers describe the metric basis.
- [ ] Colour is not the only carrier of meaning.
- [ ] A formal accessibility review is scheduled when the UI changes.
- [ ] CSP/security-header limitations are documented (GitHub Pages + inline Plotly).

## Sign-off

- [ ] Findings recorded with severity, status and recommendation.
- [ ] Residual risk accepted by the maintainer.
- [ ] Report filed under `docs/audit/`.
- [ ] `SECURITY.md` supported versions updated if needed.

## Commands

```bash
git status --short
make check
pytest -q
pytest -q -m "not raw"
pip-audit -r requirements.txt

curl -sSfL https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz -o gitleaks.tar.gz
echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  gitleaks.tar.gz" | sha256sum -c -
tar -xzf gitleaks.tar.gz gitleaks
./gitleaks detect --source . --redact --no-banner
```

For the live SHA check, download each published HTML file and compare it with the local artifact:

```bash
sha256sum nvda_dashboard.html
curl -sS https://byron92m-stack.github.io/7mag-dashboard/nvda_dashboard.html | sha256sum
```

Repeat for `index.html`, `mag7_comparison.html` and every `*_dashboard.html`.
