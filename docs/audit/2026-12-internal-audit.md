# Internal audit — December 2026

## Metadata

| Field | Value |
|---|---|
| Audited release | `v1.0.9` |
| Audited commit | `24498dd80fbacc90654595f004d10d9fdea22c0f` |
| Audit date | 2026-12-11 |
| Auditor | Maintainer-run internal review, AI-assisted, with CI evidence |
| Package version | `v1.0.10` (documentation and security policy only; runtime code unchanged from `v1.0.9`) |
| Result | Internal audit: no critical or high findings. Post-audit financial review: 1 high finding (F-01), resolved by disclosure. |

> **Post-audit addendum (2026-12-11).** An independent financial review of `v1.0.10` found F-01, a
> high-severity DCF base-year disclosure issue, plus medium/low observations. See
> [2026-12-financial-review.md](2026-12-financial-review.md). A later adversarial security review
> of `v1.0.12` found stored XSS and CI/supply-chain hardening gaps; see
> [2026-12-security-review.md](2026-12-security-review.md). The original audit below did not cover
> those reviews; the findings are recorded and resolved in the addenda.

## Executive summary

The audited release is a static, public dashboard with a Python data pipeline, committed normalized
JSON, generated HTML and GitHub Actions deployment. The internal audit found no critical or high issues. The later independent financial review found
one high-severity DCF base-year disclosure issue (F-01), recorded in the addendum above.

The strongest controls are the pinned runtime dependencies, `pip-audit` and `gitleaks` in CI,
GitHub Actions pinned by commit SHA, least-privilege workflow permissions, deterministic builds,
the golden HTML hash manifest and the absence of tracked secrets or personal data.

The main residual gaps are organisational rather than code-level: branch protection could not be
verified from an unauthenticated environment, the `gitleaks` binary is pinned by version but not
checksum-verified, there is no line-coverage threshold, and there has been no external audit or
formal WCAG review.

## Scope

In scope:

- `mag7/` — SEC client, company adapters, normalized JSON, analytics and renderers.
- `tests/` — unit, integration, formula, golden HTML and hash-manifest tests.
- `.github/workflows/` — CI, scheduled SEC refresh and Pages deployment.
- `data/` — committed normalized datasets and price CSVs; raw SEC caches are excluded.
- Security and model documentation: `SECURITY.md`, `docs/limitations.md`,
  `docs/methodology.md`, `GLOSSARY.md` and the ADRs.

Out of scope:

- SEC EDGAR, Nasdaq, GitHub, GitHub Pages and browser infrastructure.
- Accuracy of third-party data and the investment interpretation of the models.
- Formal financial, legal, privacy, accessibility or penetration-test audits.

## Method

1. **Code and design review.** Standards and Spec reviews of the TTM metric work and the NVIDIA
   EVA/DCF/Altman extraction (`v1.0.5`–`v1.0.9`), with findings fixed before release.
2. **Behavioural tests.** `pytest` suite, including independent worked examples, known-good NVDA
   regression values, renderer wiring tests and exact HTML hash checks.
3. **Supply chain.** Pinned runtime dependencies; `pip-audit` against `requirements.txt`; GitHub
   Actions pinned by commit SHA; workflow permissions reviewed.
4. **Secret handling.** `gitleaks` in CI; raw SEC caches gitignored; `SEC_USER_AGENT` only from the
   environment or a GitHub Actions secret.
5. **Deployment.** CI and Pages runs checked; all nine published HTML files compared by SHA256 with
   the local artifacts.
6. **Documentation.** Limitations, methodology, ADRs, glossary and changelog checked against the
   implemented behaviour.

## Evidence

Commands were run from a clean checkout of `24498dd` unless noted.

| Check | Command | Result |
|---|---|---|
| Version and commit | `git describe --tags --always` | `v1.0.9` / `24498dd` |
| Working tree | `git status --short` | Clean |
| Full test suite | `pytest -q` | 101 passed |
| Cache-free suite | `pytest -q -m "not raw"` | 87 passed, 14 deselected |
| Build and hashes | `make check` | OK; 8 dashboards match `tests/golden_html.json` |
| Dependency audit | `pip-audit -r requirements.txt` | No known vulnerabilities |
| Secret scan | CI `gitleaks detect` (v8.30.1) | Passed in CI for `24498dd` |
| CI | GitHub Actions | `CI` completed successfully |
| Deployment | GitHub Actions | `Deploy Pages` completed successfully |
| Live artifacts | SHA256 of 9 published files | 9/9 matched local |
| Open issues / PRs | GitHub API | 0 / 0 |
| Runtime pins | `requirements.txt` | `plotly==7.1.0`, `PyYAML==6.0.4` |
| Test pin | `requirements-dev.txt` | `pytest==9.2.0` |
| Python | CI / local | 3.12 / 3.14.10 |

## Controls verified

- **Static deployment.** No server process, accounts, database, cookies or telemetry.
- **Secrets.** No secrets tracked; `SEC_USER_AGENT` is supplied at runtime; raw caches are
  gitignored.
- **Supply chain.** Runtime dependencies pinned; `pip-audit` in CI; Actions pinned by commit SHA.
- **Workflow permissions.** CI is read-only by default; Pages uses `contents: read`, `pages: write`
  and `id-token: write`; the SEC refresh job scopes `contents: write` and `pull-requests: write`.
- **Secret scanning.** `gitleaks` runs on every push and pull request.
- **Deterministic output.** JSON has no timestamps; generated HTML is rebuilt and compared with a
  SHA256 manifest.
- **Input escaping.** Dynamic strings in the renderers pass through `html.escape`; tables escape
  headers and cells.
- **Documented limits.** Data caveats and model assumptions are recorded in
  `docs/limitations.md`, `docs/methodology.md` and the ADRs.

## Findings

Severity: Critical / High / Medium / Low / Informational.

| ID | Severity | Status | Finding | Recommendation |
|---|---|---|---|---|
| A-01 | Low | Resolved | No `SECURITY.md` or private vulnerability-reporting path. | Added `SECURITY.md` with scope, private reporting and disclosure policy. |
| A-02 | Low | Open | Branch protection on `main` could not be verified from an unauthenticated environment (GitHub API returned `401`). | Enable branch protection: require the `CI` check, require review, block force pushes and deletions. Record the setting in the next audit. |
| A-03 | Low | Open | The `gitleaks` binary is downloaded by version tag without checksum verification. | Verify the release archive SHA256 in CI, or use a pinned action with a verified digest. |
| A-04 | Informational | Accepted | No line-coverage threshold; tests are behavioural, formula and golden-file based. | Optional: add `pytest-cov` with a modest threshold, without replacing the behavioural tests. |
| A-05 | Informational | Accepted | Golden HTML hashes protect against regressions, not financial truth. | Keep the independent formula/worked-example tests and periodic filing spot-checks. |
| A-06 | Informational | Open | No formal WCAG accessibility audit; tests cover basic language/ARIA structure. | Run an axe/Lighthouse review and record results in a future audit. |
| A-07 | Informational | Accepted | Data accuracy depends on SEC XBRL tagging and adapter mappings. Validation checks internal consistency, not the filing itself. | Keep `docs/limitations.md` current; spot-check adapters against 10-K/10-Q filings each quarter. |
| A-08 | Informational | Accepted | No third-party audit, SOC 2, penetration test or financial audit. | Treat this package as an internal audit; commission external review if the project needs formal assurance. |

## Residual risk

- A compromised dependency or GitHub Action remains the highest-impact supply-chain risk, mitigated
  but not eliminated by pinning and `pip-audit`.
- A malicious or malformed SEC payload is escaped before rendering, but there has been no formal
  XSS or browser-security assessment.
- Data restatements and tag changes can silently alter normalized values; the validation layer and
  golden hashes expose changes, but they do not prove the new values are correct.
- Repository settings (branch protection, required reviews, secret scanning alerts) are outside the
  code and were not fully verifiable here.

## Sign-off

Internal audit completed on 2026-12-11 for `v1.0.9` (`24498dd`). No critical or high findings were
identified. The low and informational findings above are recorded for the next release cycle.

This sign-off is an internal engineering judgement, not an external certification.

## Reproduce

```bash
git checkout 24498dd
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt

make check
pytest -q -m "not raw"
pip-audit -r requirements.txt
```

For the live comparison, download each published HTML file and compare its SHA256 with the local
artifact, as recorded in the evidence table.
