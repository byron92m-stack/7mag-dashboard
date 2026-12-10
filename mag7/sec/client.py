"""Small SEC client with on-disk cache.

The SEC rejects some generic User-Agents and some Python TLS fingerprints with
HTTP 403. This client uses ``curl`` with browser headers (the combination that
works from the development machine) and always allows a declared contact via
``SEC_USER_AGENT``.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

from mag7.config import Company

DEFAULT_BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class SecClient:
    def __init__(
        self,
        ua: str | None = None,
        offline: bool = False,
        pause: float = 0.25,
    ) -> None:
        self.declared_ua = bool(ua or os.environ.get("SEC_USER_AGENT"))
        self.ua = ua or os.environ.get("SEC_USER_AGENT") or DEFAULT_BROWSER_UA
        self.offline = offline
        self.pause = pause

    def warning(self) -> str | None:
        if self.declared_ua:
            return None
        return (
            "SEC_USER_AGENT no está definido; se usa un User-Agent de navegador. "
            "Define un contacto real para cumplir la política SEC."
        )

    def _curl(self, url: str, out: Path) -> None:
        cmd = [
            "curl",
            "-sS",
            "--compressed",
            "-L",
            "--fail",
            "--retry",
            "2",
            "--retry-delay",
            "1",
            "-A",
            self.ua,
            "-H",
            "Accept: application/json, text/xml, text/html, */*",
            "-H",
            "Accept-Language: en-US,en;q=0.9",
            "-H",
            "Sec-Fetch-Dest: document",
            "-H",
            "Sec-Fetch-Mode: navigate",
            "-H",
            "Sec-Fetch-Site: none",
            "-H",
            "Upgrade-Insecure-Requests: 1",
            "-o",
            str(out),
            url,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            out.unlink(missing_ok=True)
            raise SystemExit(f"Error descargando {url}: {result.stderr.strip()}")

    def get(self, url: str, cache: Path, refresh: bool = False) -> bytes:
        if cache.exists() and not refresh:
            return cache.read_bytes()
        if self.offline:
            raise SystemExit(f"Offline mode: missing cache {cache}")
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_name(cache.name + ".tmp")
        self._curl(url, tmp)
        tmp.replace(cache)
        time.sleep(self.pause)
        return cache.read_bytes()

    def get_json(self, url: str, cache: Path, refresh: bool = False) -> dict:
        return json.loads(self.get(url, cache, refresh))

    # ------------------------------------------------------------------
    # SEC endpoints
    # ------------------------------------------------------------------
    def companyfacts(self, company: Company, raw_dir: Path, refresh: bool = False) -> dict:
        url = (
            "https://data.sec.gov/api/xbrl/companyfacts/"
            f"CIK{company.cik_padded}.json"
        )
        return self.get_json(url, raw_dir / "companyfacts.json", refresh)

    def submissions(self, company: Company, raw_dir: Path, refresh: bool = False) -> dict:
        url = f"https://data.sec.gov/submissions/CIK{company.cik_padded}.json"
        return self.get_json(url, raw_dir / "submissions.json", refresh)

    def filing_index(
        self,
        company: Company,
        accession: str,
        label: str,
        raw_dir: Path,
        refresh: bool = False,
    ) -> dict:
        accn_path = accession.replace("-", "")
        url = (
            f"https://www.sec.gov/Archives/edgar/data/{company.cik_int}/"
            f"{accn_path}/index.json"
        )
        return self.get_json(url, raw_dir / f"index_{label}.json", refresh)

    def filing_instance(
        self,
        company: Company,
        accession: str,
        label: str,
        raw_dir: Path,
        kind: str = "10k",
        refresh: bool = False,
    ) -> bytes:
        accn_path = accession.replace("-", "")
        base = f"https://www.sec.gov/Archives/edgar/data/{company.cik_int}/{accn_path}"
        index = self.filing_index(company, accession, label, raw_dir, refresh)
        files = [
            item["name"]
            for item in index.get("directory", {}).get("item", [])
            if item["name"].endswith("_htm.xml")
        ]
        if not files:
            raise SystemExit(
                f"No se encontró la instancia XBRL de {company.ticker} {label} ({accession})"
            )
        return self.get(
            f"{base}/{files[0]}",
            raw_dir / f"{kind}_{label}.xml",
            refresh,
        )
