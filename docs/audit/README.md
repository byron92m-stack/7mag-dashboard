# Internal audit package

This directory records the maintainer-run audit of the dashboard: scope, threat model, evidence,
findings and the release checklist. It is intentionally lightweight and reproducible from the
repository; it is not a third-party certification.

## What this is

- An internal audit of the code, data pipeline, CI and static deployment.
- A record of the checks that produced the published `1.0.x` releases.
- A reusable checklist for future releases and security-relevant changes.

## What this is not

- Not a SOC 2, ISO 27001, penetration test or financial audit.
- Not a guarantee that SEC XBRL data or the DCF/WACC/EVA assumptions are correct.
- Not a WCAG certification. Accessibility checks are structural, not a formal audit.

## Contents

| Document | Purpose |
|---|---|
| [2026-12-internal-audit.md](2026-12-internal-audit.md) | Internal audit for `v1.0.9` (`24498dd`) |
| [2026-12-financial-review.md](2026-12-financial-review.md) | Independent financial review of `v1.0.10` and disposition |
| [threat-model.md](threat-model.md) | Assets, trust boundaries, threats and controls |
| [checklist.md](checklist.md) | Reusable release audit checklist and commands |

## Scope

The audit covers:

- `mag7/` — SEC client, company adapters, normalized JSON, analytics and renderers.
- `tests/` — unit, integration, golden HTML and hash-manifest tests.
- `.github/workflows/` — CI, SEC data refresh and Pages deployment.
- `data/` — committed normalized datasets and price CSVs (raw caches are excluded).
- `SECURITY.md`, `docs/limitations.md`, `docs/methodology.md` and the ADRs.

## Reproduce the audit

From a clean checkout of the audited commit:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt

make check                         # tests + build + hash verification
pytest -q -m "not raw"             # cache-free suite
pip-audit -r requirements.txt      # dependency audit
```

`gitleaks` runs in CI. To run it locally, install the pinned version used by CI:

```bash
curl -sSfL https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz | tar -xz
./gitleaks detect --source . --redact --no-banner
```

## Cadence

Run the checklist for every release that changes code, data, dependencies or workflows. Re-run the
full audit at least quarterly and after any security-relevant change.

## Current status

- **Audited release:** `v1.0.9` (`24498dd`), 2026-12-11.
- **Post-audit review:** `v1.0.10` (`22227ff`); F-01 high DCF base-year disclosure resolved in
  `v1.0.11`. See the financial review addendum.
- **Result:** internal audit found no critical or high findings; the financial review addendum
  records one high finding, now resolved.
- **Published site:** all nine HTML files matched the local SHA256 values at audit time.
