"""Regression checks for generated HTML: language, ARIA and self-containment."""

from __future__ import annotations

import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from mag7 import paths
from mag7.render import company, nvda
from mag7.render.compare import render as render_comparison

TICKERS = ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"]
SPANISH = re.compile(
    r"[áéíóúñ¿¡]|\b("
    r"Ingresos|Ganancia|Caja neta|Deuda|Trimestre|Segmento|Valoración|Resumen|"
    r"Fortalezas|Debilidades|Riesgos|Oportunidades|Conclusiones|Márgenes|"
    r"Geografía|Precio|Acciones|Flujo|Patrimonio|Pasivos|Activos|diluido|"
    r"reportables|Comparativa|Crec\. trim\.|Lectura|Datos|Año|días|Ventas|"
    r"Costo|Gastos|Impuesto|Efectivo|Inversión|Dividendos|Recompras"
    r")\b",
    re.IGNORECASE,
)


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.skip = 0
        self.parts: list[str] = []
        self.lang: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1
        if tag == "html":
            for key, value in attrs:
                if key == "lang":
                    self.lang = value

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


class _Structure(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.external: list[tuple[str, str]] = []
        self.ids: list[str] = []
        self.tabs: list[tuple[bool, bool, str]] = []
        self.panels: list[tuple[bool, bool, str]] = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag in {"script", "link", "img", "iframe"}:
            for key in ("src", "href"):
                value = data.get(key, "")
                if value.startswith(("http://", "https://", "//")):
                    self.external.append((tag, value))
        if "id" in data:
            self.ids.append(data["id"])
        if data.get("role") == "tab":
            self.tabs.append(
                ("aria-selected" in data, "aria-controls" in data, data.get("id", ""))
            )
        if data.get("role") == "tabpanel":
            self.panels.append(
                ("aria-labelledby" in data, "aria-hidden" in data, data.get("id", ""))
            )


@pytest.fixture(scope="session")
def built_html(tmp_path_factory) -> dict[str, Path]:
    out = tmp_path_factory.mktemp("dashboards")
    nvda.render(out_path=out / "nvda_dashboard.html")
    for ticker in TICKERS:
        if ticker == "NVDA":
            continue
        company.render(ticker, out_path=out / f"{ticker.lower()}_dashboard.html")
    render_comparison(out / "mag7_comparison.html", write_data=False)
    return {
        path.name: path
        for path in out.glob("*.html")
    }


def test_visible_text_is_english(built_html: dict[str, Path]) -> None:
    files = [*built_html.values(), paths.ROOT / "index.html"]
    for path in files:
        parser = _VisibleText()
        parser.feed(path.read_text(encoding="utf-8"))
        assert parser.lang == "en", path
        text = " ".join(" ".join(parser.parts).split())
        hits = sorted({match.group(0) for match in SPANISH.finditer(text)})
        assert not hits, f"{path.name}: Spanish terms {hits}"


def test_tabs_have_panels_and_aria(built_html: dict[str, Path]) -> None:
    for path in built_html.values():
        html = path.read_text(encoding="utf-8")
        calls = set(re.findall(r"showTab\('([^']+)'", html))
        panels = set(re.findall(r'id="tab-([^"]+)"', html))
        assert calls <= panels, f"{path.name}: missing panels {calls - panels}"

        parser = _Structure()
        parser.feed(html)
        assert len(parser.ids) == len(set(parser.ids)), f"{path.name}: duplicate ids"
        assert parser.tabs, f"{path.name}: no role=tab"
        assert all(selected and controls for selected, controls, _ in parser.tabs), (
            f"{path.name}: tab missing aria-selected/aria-controls"
        )
        assert parser.panels, f"{path.name}: no role=tabpanel"
        assert all(labelled for labelled, _, _ in parser.panels), (
            f"{path.name}: tabpanel missing aria-labelledby"
        )


def test_html_is_self_contained(built_html: dict[str, Path]) -> None:
    for path in [*built_html.values(), paths.ROOT / "index.html"]:
        parser = _Structure()
        parser.feed(path.read_text(encoding="utf-8"))
        assert not parser.external, f"{path.name}: external resources {parser.external[:3]}"


def test_generated_html_matches_hash_manifest(built_html: dict[str, Path]) -> None:
    manifest = json.loads(
        (paths.ROOT / "tests" / "golden_html.json").read_text(encoding="utf-8")
    )
    for name, path in built_html.items():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == manifest[name], f"{name} changed; run: make hashes"


def test_agents_md_stays_short_and_links_readme() -> None:
    text = (paths.ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 100
    assert "README.md" in text
    assert "make test" in text


def test_valuation_labels_state_the_basis(built_html: dict[str, Path]) -> None:
    googl = (built_html["googl_dashboard.html"]).read_text(encoding="utf-8")
    assert "P/E (TTM)" in googl
    assert "P/E (FY)" in googl
    assert "EV/EBITDA (TTM)" in googl
    assert "EV/EBITDA (FY)" in googl
    assert "FCF yield (TTM)" in googl
    assert "FCF yield (FY)" in googl
    assert "EPS (TTM)" in googl
    assert "EPS (FY)" in googl

    aapl = (built_html["aapl_dashboard.html"]).read_text(encoding="utf-8")
    assert "P/E (FY)" in aapl
    assert "P/E (TTM)" not in aapl
    assert "EV/EBITDA (FY)" in aapl
    assert "EV/EBITDA (TTM)" not in aapl
    assert "FCF yield (FY)" in aapl
    assert "FCF yield (TTM)" not in aapl
    assert "EPS (FY)" in aapl
    assert "EPS (TTM)" not in aapl

    nvda = (built_html["nvda_dashboard.html"]).read_text(encoding="utf-8")
    assert "ROIC (EVA, net capital)" in nvda
    assert "P/E (TTM)" in nvda
    assert "P/E (FY)" in nvda
    assert "EV/EBITDA (FY)" in nvda
    assert "FCF yield (FY)" in nvda

    comparison = (built_html["mag7_comparison.html"]).read_text(encoding="utf-8")
    assert "P/E (TTM)" in comparison
    assert "ROIC (comparison, gross capital)" in comparison
    assert "FCF yield (TTM)" in comparison
    assert "(FY " in comparison


def test_comparison_basis_table_lists_fallbacks(built_html: dict[str, Path]) -> None:
    comparison = (built_html["mag7_comparison.html"]).read_text(encoding="utf-8")
    assert "FY fallbacks" in comparison


def test_share_dates_and_dcf_base_are_visible(built_html: dict[str, Path]) -> None:
    aapl = (built_html["aapl_dashboard.html"]).read_text(encoding="utf-8")
    assert "Shares as of" in aapl
    assert "2026-09-26" in aapl

    nvda = (built_html["nvda_dashboard.html"]).read_text(encoding="utf-8")
    assert "DCF Base (FY2026 actual)" in nvda
    assert "DCF base:" in nvda
    assert "FY2027E is not used" in nvda
    assert "Shares as of" in nvda
    assert "2026-10-25" in nvda
    assert "EntityPublicFloat (FY2026 Q2 market value)" in nvda

    comparison = (built_html["mag7_comparison.html"]).read_text(encoding="utf-8")
    assert "Shares as of" in comparison


def test_market_estimates_are_separate_and_labelled(built_html: dict[str, Path]) -> None:
    for name in ("aapl_dashboard.html", "nvda_dashboard.html", "mag7_comparison.html"):
        html = (built_html[name]).read_text(encoding="utf-8")
        assert "Market estimates (third-party)" in html
        assert "Forward P/E" in html
        assert "5Y median P/E" in html
        assert "YTD price return" in html
        assert "not SEC XBRL" in html
    aapl = (built_html["aapl_dashboard.html"]).read_text(encoding="utf-8")
    assert "Forward P/E (consensus FY2027E)" in aapl
    assert "Nasdaq analyst earnings forecast" in aapl
