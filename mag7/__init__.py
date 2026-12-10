"""Mag7 financial dashboards.

The package separates four concerns:

- ``mag7.config``: company registry and per-company settings.
- ``mag7.sec``: SEC HTTP client, cache and XBRL fact helpers.
- ``mag7.companies``: company-specific normalization adapters.
- ``mag7.render``: self-contained HTML renderers.
"""

__version__ = "0.9.10"
