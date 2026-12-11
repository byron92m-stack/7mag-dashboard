# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| `1.0.x` | Yes |
| `< 1.0` | No |

Security fixes are applied to the latest released `1.0.x` version on `main`.

## Reporting a vulnerability

Please do **not** open a public issue containing exploit details.

1. Use GitHub's private vulnerability reporting: **Security → Advisories → Report a vulnerability**.
2. If private reporting is not available, open a minimal public issue asking the maintainer to
   enable a private channel. Do not include reproduction steps or sensitive data in that issue.
3. Include the affected version or commit, the impact, reproduction steps and any suggested fix.

The maintainer aims to acknowledge a report within five business days, triage it, and coordinate a
fix and disclosure timeline with the reporter.

## Scope

In scope:

- Python data pipeline under `mag7/` (SEC client, adapters, normalizers, analytics, renderers).
- Generated static HTML and the GitHub Pages deployment.
- GitHub Actions workflows and repository configuration.
- Handling of `SEC_USER_AGENT` and repository secrets.
- Dependency and supply-chain issues in the pinned runtime.

Out of scope:

- Accuracy of SEC, Nasdaq or third-party data, and the financial models built on it. See
  [Limitations](docs/limitations.md).
- GitHub, GitHub Pages, SEC EDGAR, Nasdaq or browser infrastructure.
- Investment advice. The dashboards are research and educational material, not recommendations.

## Security model (summary)

- The published site is static: no server process, no accounts, no database, no cookies and no
  telemetry.
- No secrets are tracked. `SEC_USER_AGENT` is supplied through the environment or a GitHub Actions
  secret; raw SEC caches are gitignored.
- Runtime dependencies are pinned (`plotly==7.1.0`, `PyYAML==6.0.4`); `pip-audit==2.10.1` is
  pinned and Dependabot watches pip and GitHub Actions.
- CI runs `pip-audit` and `gitleaks` on every push and pull request. The gitleaks archive is
  checksum-verified.
- GitHub Actions are pinned by commit SHA. CI is read-only; the refresh workflow scopes
  `contents`/`pull-requests` write; Pages uses `contents: read`, `pages: write` and `id-token`.
- Every dynamic string rendered into HTML is escaped, including NVDA table cells and inline Plotly
  JSON. Regression tests inject synthetic payloads.
- SEC XML parsing rejects DTD/entity declarations and documents over 100 MB; cache paths are
  sanitised before use.
- Generated files are deterministic and verified against `tests/golden_html.json`. The manifest is
  a regression snapshot, not an authenticity control; review and branch protection are the
  integrity gate.
- The repository is public and contains no user accounts or personal data.

## Threat model

The assets, trust boundaries, threats and residual risks are documented in
[docs/audit/threat-model.md](docs/audit/threat-model.md).

## Internal audit

The internal audit package lives in [docs/audit/](docs/audit/). The latest report is
[docs/audit/2026-12-internal-audit.md](docs/audit/2026-12-internal-audit.md).

This is an internal, maintainer-run audit with automated CI evidence. It is **not** a third-party
certification, SOC 2 report, penetration test or financial audit. The latest adversarial security
review is [docs/audit/2026-12-security-review.md](docs/audit/2026-12-security-review.md).

## Disclosure

Please give the maintainer a reasonable opportunity to fix the issue before public disclosure.
Credit will be given in the release notes unless the reporter prefers to remain anonymous.

---

Last reviewed: 2026-12-11 against `v1.0.13`.
