"""Diagnóstico offline e público, utilizável também no backend empacotado."""
import json
from importlib.metadata import PackageNotFoundError, version

from .configuracao import configuracao_gemini
from .exceptions import ProviderError


def diagnosticar():
    dados = {"provedor": "Google Gemini", "rede_utilizada": False}
    try:
        dados["sdk_versao"] = version("google-genai")
        from google import genai
        from google.genai import types
        dados["sdk_importado"] = callable(genai.Client) and hasattr(types, "GenerateContentConfig")
    except (ImportError, PackageNotFoundError):
        dados["sdk_importado"] = False
    try:
        c = configuracao_gemini()
        dados.update(chave_presente=bool(c.chave), habilitado=c.habilitado,
                     modelo=c.modelo if c.modelo.startswith("gemini-") else "modelo personalizado")
    except ProviderError as exc:
        dados["configuracao_erro"] = exc.dados_publicos()
    return dados


if __name__ == "__main__":
    print(json.dumps(diagnosticar(), ensure_ascii=True))
