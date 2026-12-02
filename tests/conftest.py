"""Isolamento da suíte de testes frente a credenciais/configurações reais em `.env`."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolate_test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIVE_SOURCE_MODE", "simulator")
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("TTS_API_KEY", "")
    monkeypatch.setenv("OPERATOR_TOKEN", "")
    monkeypatch.setenv("OBS_ENABLED", "false")
    monkeypatch.setenv("OBS_WS_PASSWORD", "")
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "")
