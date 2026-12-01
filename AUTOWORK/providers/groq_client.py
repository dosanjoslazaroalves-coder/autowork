"""Inferência operacional via GroqCloud."""
import logging
import os
import time
from functools import lru_cache
from .exceptions import ProviderError

logger = logging.getLogger(__name__)
BASE_URL = "https://api.groq.com/openai/v1"

@lru_cache(maxsize=1)
def _client(key):
    from openai import OpenAI
    return OpenAI(api_key=key, base_url=BASE_URL, timeout=5.0, max_retries=0)

def gerar(prompt, schema=None):
    key = os.getenv("CHAVE_API_INTERPRETADOR", "").strip()
    if not key:
        raise ProviderError("GroqCloud não configurada")
    args = {"model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), "messages": [{"role": "user", "content": prompt}], "max_completion_tokens": 1024}
    if schema:
        args["response_format"] = {"type": "json_schema", "json_schema": {"name": "autowork", "strict": True, "schema": schema}}
    inicio = time.perf_counter()
    try:
        resposta = _client(key).chat.completions.create(**args)
        texto = resposta.choices[0].message.content
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("resposta vazia")
        return texto
    except Exception as exc:
        logger.warning("GroqCloud indisponível (%s)", type(exc).__name__)
        raise ProviderError("GroqCloud indisponível") from None
    finally:
        logger.info("Latência GroqCloud: %.1f ms", (time.perf_counter()-inicio)*1000)
