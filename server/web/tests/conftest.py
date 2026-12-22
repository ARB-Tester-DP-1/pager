"""Gemeinsame Einstellungen für alle Website-Tests."""
import pytest


@pytest.fixture(autouse=True)
def _ohne_zeitabgleich(monkeypatch):
    """Die Prüfung auf den Zeitabgleich (H2) hängt vom Rechner ab (/run/systemd/timesync).
    In den Tests abgeschaltet; die Tests zu H2 schalten sie selbst wieder ein."""
    monkeypatch.setenv("PAGER_ZEITABGLEICH", "aus")
