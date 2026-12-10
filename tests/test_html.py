"""Regression checks for generated HTML: language, ARIA and self-containment."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from mag7 import paths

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
        self.tabs: list[tuple[str, bool, bool]] = []
        self.panels: list[tuple[str, bool, bool]] = []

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


def _html_files() -> list[Path]:
    return sorted(paths.ROOT.glob("*_dashboard.html")) + [
        paths.comparison_dashboard_path(),
        paths.ROOT / "index.html",
    ]


def test_visible_text_is_english() -> None:
    for path in _html_files():
        parser = _VisibleText()
        parser.feed(path.read_text(encoding="utf-8"))
        assert parser.lang == "en", path
        text = " ".join(" ".join(parser.parts).split())
        hits = sorted({match.group(0) for match in SPANISH.finditer(text)})
        assert not hits, f"{path.name}: Spanish terms {hits}"


def test_tabs_have_panels_and_aria() -> None:
    for path in _html_files():
        if path.name == "index.html":
            continue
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


def test_html_is_self_contained() -> None:
    for path in _html_files():
        parser = _Structure()
        parser.feed(path.read_text(encoding="utf-8"))
        assert not parser.external, f"{path.name}: external resources {parser.external[:3]}"


def test_agents_md_stays_short_and_links_readme() -> None:
    text = (paths.ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 100
    assert "README.md" in text
    assert "make test" in text
