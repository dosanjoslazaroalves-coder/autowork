"""Conversação Gemini bloqueada até confirmação de elegibilidade."""
import logging
import os
import time
from functools import lru_cache
from .exceptions import ProviderError

logger = logging.getLogger(__name__)

@lru_cache(maxsize=1)
def _client(key):
    from google import genai
    from google.genai import types
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=10000))

def gerar(mensagens):
    if os.getenv("AUTOWORK_GEMINI_ELEGIVEL", "").lower() != "true":
        raise ProviderError("Gemini desativado: elegibilidade não confirmada")
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise ProviderError("Gemini não configurado")
    inicio = time.perf_counter()
    try:
        from google.genai import types
        sistema = next ( (m["content"] for m in mensagens if m["role"] == "system"), "")
        contents = [types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])]) for m in mensagens if m["role"] != "system"]
        resposta = _client(key).models.generate_content(model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"), contents=contents, config=types.GenerateContentConfig(system_instruction=sistema, max_output_tokens=512))
        if not resposta.text:
            raise ValueError("resposta vazia")
        return resposta.text.strip()
    except Exception as exc:
        logger.warning("Gemini indisponível (%s)", type(exc).__name__)
        raise ProviderError("Gemini indisponível") from None
    finally:
        logger.info("Latência Gemini: %.1f ms", (time.perf_counter()-inicio)*1000)
