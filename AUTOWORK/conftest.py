"""Testes automatizados nunca herdam chaves pessoais nem o .env do operador."""
import pytest


@pytest.fixture(autouse=True)
def isolar_credenciais_de_teste(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTOWORK_CONFIG_FILE", str(tmp_path / "sem-credenciais.env"))
    for nome in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "CHAVE_API_INTERPRETADOR"):
        monkeypatch.setenv(nome, "")
    monkeypatch.setenv("AUTOWORK_GEMINI_ELEGIVEL", "false")
