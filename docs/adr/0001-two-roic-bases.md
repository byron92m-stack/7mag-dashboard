# ADR 0001 — Two ROIC definitions by design

## Status

Accepted.

## Context

The Mag7 comparison needs a comparable return metric across seven companies with very different
cash balances. The NVIDIA dashboard also has an EVA model that intentionally charges capital net of
cash and marketable securities.

Using one definition globally would either distort the cross-company comparison or change NVIDIA's
EVA model.

## Decision

Keep two explicit metrics:

- `ROIC (comparison, gross capital)` = NOPAT TTM / (equity + total debt).
- `ROIC (EVA, net capital)` = NVIDIA's EVA definition, net of cash and marketable securities.

They must never be labeled simply `ROIC`.

## Consequences

- The comparison and NVIDIA dashboard can differ numerically without being inconsistent.
- The glossary and UI labels must state the basis.
- Any future ROIC must declare its capital definition.
