"""Configuração Gemini local; ambiente do processo tem precedência ao .env."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .exceptions import ProviderError

MODELO_GEMINI_PADRAO = "gemini-3.1-flash-lite"


@dataclass(frozen=True)
class ConfiguracaoGemini:
    chave: str = field(repr=False)
    modelo: str = MODELO_GEMINI_PADRAO
    habilitado: bool = False


def arquivo_configuracao() -> Path:
    caminho = os.environ.get("AUTOWORK_CONFIG_FILE", "").strip()
    if caminho:
        p = Path(caminho)
        if not p.is_absolute():
            raise ProviderError("AUTOWORK_CONFIG_FILE deve indicar um caminho absoluto.",
                                codigo="configuracao_invalida")
        return p
    if getattr(sys, "frozen", False):
        # Distribuições locais dentro do checkout Documentos/AUTOWORK usam
        # a configuração da mesma instalação que o operador está editando.
        for raiz in Path(sys.executable).resolve().parents:
            if (raiz.name.casefold() == "autowork" and (raiz / "core/servico_api.py").is_file()
                    and (raiz / "providers/gemini_client.py").is_file() and (raiz / ".env").is_file()):
                return raiz / ".env"
        estado = os.environ.get("AUTOWORK_STATE_DIR")
        return (Path(estado) if estado else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AUTOWORK") / ".env"
    return Path(__file__).resolve().parents[1] / ".env"


def configuracao_gemini() -> ConfiguracaoGemini:
    arquivo = arquivo_configuracao()
    valores = {}
    if arquivo.is_file():
        try:
            from dotenv import dotenv_values
            # Não expanda valores nem importe configurações de outros módulos.
            valores = dotenv_values(arquivo, encoding="utf-8-sig", interpolate=False)
        except ImportError:
            raise ProviderError("A dependência python-dotenv não está instalada no ambiente do AUTOWORK.",
                                codigo="dependencia_ausente") from None
        except (OSError, UnicodeError):
            raise ProviderError("Não consegui ler a configuração local do chatbot.",
                                codigo="configuracao_invalida") from None

    def obter(nome, padrao=""):
        return str(os.environ.get(nome, valores.get(nome) or padrao)).strip()

    # Uma variável explicitamente vazia também sobrepõe o arquivo (permite
    # desabilitar/configurar testes sem reutilizar uma credencial pessoal).
    if "GEMINI_API_KEY" in os.environ:
        chave = obter("GEMINI_API_KEY")
    elif "GOOGLE_API_KEY" in os.environ:
        chave = obter("GOOGLE_API_KEY")
    else:
        chave = str(valores.get("GEMINI_API_KEY") or valores.get("GOOGLE_API_KEY") or "").strip()
    return ConfiguracaoGemini(chave=chave,
        modelo=obter("GEMINI_MODEL", MODELO_GEMINI_PADRAO) or MODELO_GEMINI_PADRAO,
        habilitado=obter("AUTOWORK_GEMINI_ELEGIVEL", "false").lower() == "true")
