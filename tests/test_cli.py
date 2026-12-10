"""Tests for CLI dispatch and SEC client guardrails."""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path

import pytest

from mag7 import cli
from mag7.sec.client import DEFAULT_USER_AGENT, SecClient


def test_fetch_dispatches_annual_and_quarterly_for_generic_tenant(monkeypatch) -> None:
    calls: list[tuple[str, tuple]] = []

    class FakeAdapter:
        def __init__(self, name: str) -> None:
            self.name = name

        def main(self, flags) -> int:
            calls.append((self.name, tuple(flags)))
            return 0

    def fake_import(name: str):
        return FakeAdapter(name.rsplit(".", 1)[-1])

    monkeypatch.setattr("importlib.import_module", fake_import)
    args = Namespace(
        ticker="AAPL",
        refresh=True,
        offline=False,
        quarters_only=False,
        annual_only=False,
    )
    assert cli.cmd_fetch(args) == 0
    assert calls == [("annual", ("--refresh",)), ("quarterly", ("--refresh",))]


def test_fetch_respects_quarters_only(monkeypatch) -> None:
    calls: list[str] = []

    class FakeAdapter:
        def main(self, flags) -> int:
            calls.append("called")
            return 0

    monkeypatch.setattr("importlib.import_module", lambda name: FakeAdapter())
    args = Namespace(
        ticker="TSLA",
        refresh=False,
        offline=True,
        quarters_only=True,
        annual_only=False,
    )
    assert cli.cmd_fetch(args) == 0
    assert calls == ["called"]


def test_sec_client_blocks_network_without_declared_contact(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    client = SecClient()
    assert client.ua == DEFAULT_USER_AGENT
    with pytest.raises(SystemExit, match="SEC_USER_AGENT"):
        client._curl("https://data.sec.gov/example.json", tmp_path / "out.json")


def test_sec_client_accepts_declared_contact(monkeypatch) -> None:
    monkeypatch.setenv("SEC_USER_AGENT", "Audit Bot audit@example.com")
    client = SecClient()
    assert client.declared_ua is True
    assert client.warning() is None
