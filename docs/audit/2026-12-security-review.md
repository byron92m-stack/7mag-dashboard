# Adversarial security review — December 2026

## Metadata

| Field | Value |
|---|---|
| Source | Independent adversarial review provided by the maintainer |
| Reviewed release | `v1.0.12` (`e59c7f0`) |
| Review date | 2026-12-11 |
| Relationship to internal audit | Security addendum to [2026-12-internal-audit.md](2026-12-internal-audit.md) |
| Result | 0 critical, 0 high, 4 medium, 6 low, 1 informational |
| Disposition | Medium and low findings resolved or documented in `v1.0.13` |

## Summary

The review found no unauthenticated remote code execution or secret-exfiltration path, but it did
find stored XSS in the renderers and several CI/supply-chain hardening gaps. The site has no
accounts, cookies or server-side sessions, so the realistic XSS impact is defacement and phishing
rather than session theft. The highest-leverage controls are escaping every dynamic string,
limiting CI token scope, verifying downloaded binaries and reviewing data-refresh PRs.

## Findings and disposition

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| S-01 | Medium | Generic dashboard interpolated price metadata, 10-Q labels/accessions, `q_note` and sector without escaping. | Resolved: all dynamic strings in the generic renderer are escaped; regression test with a synthetic payload. |
| S-02 | Medium | NVIDIA dashboard `table()` did not escape headers/cells, and inline Plotly JSON could break out of `</script>`. | Resolved: table headers/cells are escaped and Plotly JSON uses `_json_for_script` (`<`, `>`, `&`, U+2028/2029). Regression tests added. |
| S-03 | Medium | CI had no explicit `permissions`, downloaded `gitleaks` without checksum and installed `pip-audit` unpinned. | Resolved: `permissions: contents: read`; gitleaks archive SHA256 verified; `pip-audit==2.10.1` pinned in `requirements-dev.txt`. |
| S-04 | Medium | The refresh workflow updated golden hashes before running tests; hashes are regression, not authenticity. | Resolved: non-hash tests run before `make hashes`, and the PR body states that review/branch protection is the integrity gate. Branch protection remains an operational control. |
| S-05 | Low | Security docs overclaimed escaping and least privilege. | Resolved: `SECURITY.md` and the threat model now describe the actual controls and limits. |
| S-06 | Low | `ElementTree` could expand internal entities and had no size limit. | Resolved: `mag7/sec/xml.py` rejects DTD/entity declarations and documents larger than 100 MB; all adapters use it. |
| S-07 | Low | SEC accession/label values were used in cache paths without sanitisation. | Resolved: accession must be digits; labels and filenames are reduced to a safe allowlist. |
| S-08 | Low | Dependencies were pinned but without hashes/lockfile; no Dependabot/CodeQL/SBOM. | Partially resolved: Dependabot added for pip and GitHub Actions, `pip-audit` pinned. Hashes/lockfile, CodeQL and SBOM remain backlog. |
| S-09 | Low | No CSP or security headers. | Accepted/documented: GitHub Pages does not allow custom headers, and the dashboards rely on inline Plotly scripts and handlers. A strict CSP would break the current rendering. |
| S-10 | Low | Threat model referenced `v1.0.9` and the checklist lacked XSS/CI/XML checks. | Resolved: threat model updated; checklist expanded. |
| S-11 | Informational | Future prompt-injection risk if an agent reads filings, issues or PRs. | Accepted: no such agent exists today; recorded as a future design constraint. |

## Controls verified

- `gitleaks` reported no leaks across history.
- No secrets or PII tracked; `data/raw` is ignored and not published.
- `yaml.safe_load`; `subprocess` without `shell=True`; TLS and timeouts in the SEC client.
- Actions pinned by commit SHA; CI is now read-only.
- 112 tests pass, including new XSS/XML/path tests.
- No external runtime resources; the HTML is self-contained.

## Residual risk

- Branch protection, 2FA, secret-scanning alerts and the repository’s default token policy are
  GitHub settings and could not be verified from the checkout.
- There is no CSP; the realistic XSS impact is limited by the absence of auth and cookies, but
  defacement/phishing remains possible if a malicious string reaches a renderer.
- Dependency hashes/lockfile, CodeQL and SBOM are still backlog.
- A future agent that reads untrusted filings or issues would need prompt-injection controls.

## Verification

- `pytest -q`: 112 passed.
- `pytest -q -m "not raw"`: 98 passed, 14 deselected.
- `make check`: OK; golden hashes updated intentionally for the escaping fixes.
- CI and Deploy Pages green for the remediation commit.
- Published HTML compared with local SHA256 after deployment.
