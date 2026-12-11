# Threat model

Scope: the static dashboard, the Python extraction pipeline and the GitHub Actions deployment
defined in the [internal audit](2026-12-internal-audit.md). This is a lightweight model, reviewed
alongside each release audit.

## Assets

| Asset | Why it matters |
|---|---|
| Source code and data adapters | Define every number shown on the site |
| Committed normalized JSON and price CSVs | Reproducible inputs for generated dashboards |
| Generated HTML | Public output served by GitHub Pages |
| `SEC_USER_AGENT` | Contact identity required by the SEC; must not leak |
| GitHub Actions secrets and `GITHUB_TOKEN` | Can modify the repository or deployment |
| CI/CD configuration | Determines what reaches `main` and Pages |
| Maintainer credentials | Can push code and change repository settings |

## Actors

- Maintainer and trusted contributors.
- Automated workflows (CI, scheduled SEC refresh, Pages).
- GitHub, GitHub Actions, SEC EDGAR, Nasdaq and the browser.
- External users of the public site.
- Opportunistic attackers and automated scanners.

## Trust boundaries

```text
SEC EDGAR / Nasdaq
        │  untrusted files and prices
        ▼
  mag7 fetch / adapters          ← SEC_USER_AGENT, network
        │  normalized JSON
        ▼
  mag7 analytics / renderers     ← trusted code, escaped output
        │  generated HTML
        ▼
  GitHub Actions artifact
        │  Pages deployment
        ▼
     Browser                    ← public, untrusted environment
```

Data crossing from SEC/Nasdaq into the pipeline is untrusted. Code, workflow definitions and
reviewed JSON are trusted at the level of the `main` branch, which is why branch protection and
required checks matter.

## Threats and controls

| Threat | Impact | Existing controls | Residual risk |
|---|---|---|---|
| Compromised Python dependency | Code execution in CI or maintainer machines; altered output | Pinned runtime versions; `pip-audit`; small dependency set | A new zero-day or a malicious release inside the pinned version remains possible |
| Compromised GitHub Action or release asset | Repository or Pages compromise | Actions pinned by commit SHA; least-privilege workflow permissions; gitleaks archive checksum-verified | A compromised release that also alters its checksum file remains possible |
| Secret leakage (`SEC_USER_AGENT`, tokens) | Contact data exposure; workflow abuse | Secret supplied via environment/GitHub secret; `gitleaks`; raw caches gitignored; no secrets in tracked files | A maintainer could still paste a secret into a commit; branch protection and review reduce the window |
| Malicious SEC/narrative content rendered into HTML | Stored XSS or visual defacement | Every dynamic string is escaped, including table headers/cells and inline Plotly JSON; synthetic XSS tests | No CSP; defacement/phishing remains possible if escaping regresses |
| Data poisoning or restatement | Misleading financial output | Validation layer, deterministic JSON, golden hashes, filing links, refresh PR review | Hashes are regression, not authenticity; review and branch protection are the integrity gate |
| Unauthorized push to `main` | Arbitrary code or content published | GitHub authentication; CI required on pushes/PRs | Branch protection could not be verified from the audit environment (A-02) |
| CI token abuse | Unauthorized PRs or content writes | CI is read-only; refresh scopes `contents`/`pull-requests` write; Pages is scoped | A compromised refresh workflow can still open/update its data PR |
| Denial of service or workflow spam | Wasted CI minutes; delayed releases | GitHub-hosted runners; concurrency groups for Pages and SEC refresh | A public repository can still receive abusive PRs/issues; GitHub controls apply |
| PII exposure | Privacy harm | No user accounts, forms, cookies or telemetry; only public filings | Third-party filing content could contain personal names; it is public source data |
| Static-site defacement | Reputational damage | Pages deploys only from `main`; CI build and hash check | Depends on repository and GitHub account security |

## Security assumptions

- GitHub account security (2FA, strong credentials) is maintained outside the repository.
- SEC and Nasdaq data are public; the pipeline does not process private customer data.
- The site is informational; it has no authentication, payments or server-side sessions.
- Generated HTML is served over HTTPS by GitHub Pages.

## Out of scope

- GitHub platform security, Pages availability and browser vulnerabilities.
- SEC EDGAR and Nasdaq availability, correctness or terms of use.
- Financial, legal, accounting, privacy and accessibility compliance audits.
- Denial-of-service against GitHub infrastructure.

## Review triggers

Review this model when any of the following changes:

- a new runtime dependency, external data source or third-party Action;
- a new workflow permission, secret or deployment target;
- user input, accounts, cookies or any server-side component;
- a security-relevant bug, incident or disclosure.

Last reviewed: 2026-12-11 against `v1.0.13`.
