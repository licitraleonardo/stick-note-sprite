"""Quello che vale per tutti i test.

Senza TOKEN il server non lascia scrivere nessuno: e' voluto, perche' una
configurazione a meta' deve chiudere. I test pero' girano senza token per
davvero, quindi lo dicono a voce alta una volta sola, qui.
"""

import pytest


@pytest.fixture(autouse=True)
def senza_token(monkeypatch):
    monkeypatch.setenv("SENZA_TOKEN", "1")
