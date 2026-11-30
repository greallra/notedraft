"""Shared test setup."""

import pytest


@pytest.fixture(autouse=True)
def default_provider(monkeypatch):
    # Every test starts on the default provider, whatever MODEL_PROVIDER is set to in your shell.
    monkeypatch.delenv("MODEL_PROVIDER", raising=False)
