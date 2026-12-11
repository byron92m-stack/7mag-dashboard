"""Small SEC client with on-disk cache.

The SEC requires a descriptive ``User-Agent`` with a contact. This client does
not impersonate a browser: it uses ``SEC_USER_AGENT`` when provided and falls
back to a project-level identifier with a warning. Set a real contact in
``SEC_USER_AGENT`` if you plan to download filings regularly.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

from mag7 import __version__
from mag7.config import Company

DEFAULT_USER_AGENT = (
    f"mag7-dashboard/{__version__} (offline placeholder; set SEC_USER_AGENT)"
)


def _safe_label(label: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]", "_", str(label)).strip("._")
    return cleaned or "filing"


def _safe_accession(accession: str) -> str:
    cleaned = re.sub(r"\D", "", str(accession))
    if not cleaned:
        raise ValueError("invalid SEC accession")
    return cleaned


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]", "_", Path(str(name)).name).strip("._")
    return cleaned or "instance.xml"


class SecClient:
    def __init__(
        self,
        ua: str | None = None,
        offline: bool = False,
        pause: float = 0.25,
    ) -> None:
        self.declared_ua = bool(ua or os.environ.get("SEC_USER_AGENT"))
        self.ua = ua or os.environ.get("SEC_USER_AGENT") or DEFAULT_USER_AGENT
        self.offline = offline
        self.pause = pause

    def warning(self) -> str | None:
        if self.declared_ua:
            return None
        return (
            "SEC_USER_AGENT is not set; network downloads are blocked. "
            "Set SEC_USER_AGENT with a name and contact email."
        )

    def _curl(self, url: str, out: Path) -> None:
        if not self.declared_ua:
            raise SystemExit(
                "SEC_USER_AGENT is not set. The SEC requires a User-Agent with "
                "contact information. Set one before downloading:\n"
                "  export SEC_USER_AGENT='Your Name your@email.com'\n"
                "You can keep using local caches with --offline."
            )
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
            "--connect-timeout",
            "10",
            "--max-time",
            "60",
            "-A",
            self.ua,
            "-H",
            "Accept: application/json, text/xml, text/html, */*",
            "-H",
            "Accept-Language: en-US,en;q=0.9",
            "-o",
            str(out),
            url,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired as exc:
            out.unlink(missing_ok=True)
            raise SystemExit(f"Timeout downloading {url}") from exc
        if result.returncode != 0:
            out.unlink(missing_ok=True)
            raise SystemExit(f"Error downloading {url}: {result.stderr.strip()}")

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
        accn_path = _safe_accession(accession)
        safe_label = _safe_label(label)
        url = (
            f"https://www.sec.gov/Archives/edgar/data/{company.cik_int}/"
            f"{accn_path}/index.json"
        )
        return self.get_json(url, raw_dir / f"index_{safe_label}.json", refresh)

    def filing_instance(
        self,
        company: Company,
        accession: str,
        label: str,
        raw_dir: Path,
        kind: str = "10k",
        refresh: bool = False,
    ) -> bytes:
        accn_path = _safe_accession(accession)
        safe_label = _safe_label(label)
        safe_kind = _safe_label(kind)
        base = f"https://www.sec.gov/Archives/edgar/data/{company.cik_int}/{accn_path}"
        index = self.filing_index(company, accession, label, raw_dir, refresh)
        files = [
            item["name"]
            for item in index.get("directory", {}).get("item", [])
            if item["name"].endswith("_htm.xml")
        ]
        if not files:
            raise SystemExit(
                f"XBRL instance not found for {company.ticker} {label} ({accession})"
            )
        filename = _safe_filename(files[0])
        return self.get(
            f"{base}/{filename}",
            raw_dir / f"{safe_kind}_{safe_label}.xml",
            refresh,
        )
