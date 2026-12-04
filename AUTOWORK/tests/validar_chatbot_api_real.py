"""Teste real opt-in. Somente prompts fictícios; nunca imprime credenciais/corpos de erro."""
from __future__ import annotations

import json
import socket
import sys
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from google import genai
    from google.genai import types, errors
    from providers.configuracao import configuracao_gemini
    from providers.gemini_client import _traduzir_erro
    from conversa.chatbot import Chatbot
    from importlib.metadata import version

    config = configuracao_gemini()
    report = {"provedor": "Google Gemini", "sdk": version("google-genai"),
              "modelo": config.modelo if config.modelo.startswith("gemini-") else "modelo personalizado",
              "chave_presente": bool(config.chave), "habilitado": config.habilitado, "testes": []}
    report["cabecalhos"] = ["x-goog-api-key (valor omitido)", "Content-Type: application/json"]
    # A API exige deadline de pelo menos 10 s; 8 s gera HTTP 400 antes
    # de validar a chave ou executar a geração.
    opts = types.HttpOptions(timeout=15000, retry_options=types.HttpRetryOptions(attempts=1))
    if "--negativos" in sys.argv:
        try:
            with genai.Client(api_key="AUTOWORK_CHAVE_INVALIDA_TESTE", http_options=opts) as cliente:
                cliente.models.generate_content(model=config.modelo, contents="Responda apenas OK.",
                    config=types.GenerateContentConfig(max_output_tokens=8))
        except errors.APIError as exc:
            report["testes"].append({"nome":"chave_invalida_real", "http":exc.code,
                                     "rejeitada":exc.code in {400,401,403}})
        except Exception as exc:
            report["testes"].append({"nome":"chave_invalida_real", "erro_tipo":type(exc).__name__})
        sock = socket.socket()
        sock.bind(("127.0.0.1",0))
        porta = sock.getsockname()[1]
        sock.close()
        try:
            with genai.Client(api_key="AUTOWORK_CHAVE_INVALIDA_TESTE",http_options=types.HttpOptions(
                base_url=f"http://127.0.0.1:{porta}", timeout=1000,
                retry_options=types.HttpRetryOptions(attempts=1))) as cliente:
                # O cliente é real; só a seleção do endpoint local é injetada.
                # Não há resposta simulada nem alteração do provedor de produção.
                with patch("providers.gemini_client._client",return_value=cliente), patch(
                    "providers.gemini_client.configuracao_gemini",
                    return_value=type(config)(chave="ficticia",modelo=config.modelo,habilitado=True)):
                    r = Chatbot().responder("Teste fictício de conexão.")
                report["testes"].append({"nome":"falha_conexao_real", "status":"falha" if not r["sucesso"] else "inesperado",
                                         "erro":r.get("erro")})
        except Exception as exc:
            report["testes"].append({"nome":"falha_conexao_real", "erro_tipo":type(exc).__name__})
        arquivo = "api-negativos.json"
    else:
        arquivo = "api-positiva.json"
        if not config.chave or not config.habilitado:
            report["status"] = "BLOQUEADO_POR_CONFIGURACAO"
        else:
            inicio=time.perf_counter()
            try:
                with genai.Client(api_key=config.chave,http_options=opts) as cliente:
                    modelo=cliente.models.get(model=config.modelo)
                    report["testes"].append({"nome":"modelo_autenticado", "disponivel":bool(modelo.name)})
                    resposta=cliente.models.generate_content(model=config.modelo,contents="Responda somente teste confirmado.",
                        config=types.GenerateContentConfig(max_output_tokens=32))
                    texto=resposta.text or ""
                    report["testes"].append({"nome":"geracao_direta_real", "texto_recebido":bool(texto.strip()),
                        "resposta_ficticia":texto[:200], "ms":round((time.perf_counter()-inicio)*1000)})
                    report["status"]="SUCESSO" if texto.strip() else "RESPOSTA_VAZIA"
            except Exception as exc:
                erro=_traduzir_erro(exc)
                report["status"]="FALHA"
                report["erro"]=erro.dados_publicos()
    pasta=ROOT/"docs/validacao_chatbot"
    pasta.mkdir(exist_ok=True,parents=True)
    (pasta/arquivo).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))


if __name__=="__main__":
    main()
