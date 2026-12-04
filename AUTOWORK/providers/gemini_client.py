"""Conversação Gemini com configuração local e erros públicos sem credenciais."""
import logging
import time
from functools import lru_cache
from .exceptions import ProviderError
from .configuracao import configuracao_gemini

logger = logging.getLogger(__name__)

@lru_cache(maxsize=1)
def _client(key):
    from google import genai
    from google.genai import types
    # Um único retry é controlado abaixo. Não multiplique tentativas do SDK.
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=10000,
        retry_options=types.HttpRetryOptions(attempts=1)))


def _traduzir_erro(exc):
    status = getattr(exc, "code", None)
    if not isinstance(status, int):
        status = None
    if isinstance(exc, ImportError):
        return ProviderError("O SDK google-genai não está instalado no ambiente do AUTOWORK.", codigo="dependencia_ausente")
    if status in {400, 401}:
        return ProviderError("O Gemini recusou a autenticação ou a solicitação. Verifique a chave e a configuração da API.",
                             codigo="autenticacao_ou_requisicao_invalida", http_status=status)
    if status == 403:
        return ProviderError("O Gemini negou o acesso. Verifique as permissões e restrições da chave e a habilitação da API.",
                             codigo="acesso_negado", http_status=status)
    if status == 404:
        return ProviderError("O modelo Gemini configurado não foi encontrado ou não está disponível para essa conta.",
                             codigo="modelo_indisponivel", http_status=status)
    if status == 429:
        return ProviderError("O limite de requisições ou a cota do Gemini foi atingido. Aguarde e verifique a cota da conta.",
                             codigo="limite_ou_cota", http_status=status, temporario=True)
    if status is not None and status >= 500:
        return ProviderError("O Gemini está temporariamente indisponível. Tente novamente em instantes.",
                             codigo="servico_indisponivel", http_status=status, temporario=True)
    if type(exc).__name__ in {"ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout", "TimeoutException", "TimeoutError"}:
        return ProviderError("O Gemini demorou a responder. A conversa foi preservada; você pode tentar novamente.",
                             codigo="timeout", temporario=True)
    if type(exc).__name__ in {"ConnectError", "NetworkError", "ProxyError", "RemoteProtocolError", "ConnectionError", "SSLError"}:
        return ProviderError("Não consegui conectar ao Gemini. Verifique a internet, o proxy ou o firewall e tente novamente.",
                             codigo="falha_conexao", temporario=True)
    return ProviderError("Não foi possível obter uma resposta válida do Gemini.", codigo="resposta_invalida", http_status=status)

def gerar(mensagens):
    config = configuracao_gemini()
    if not config.habilitado:
        raise ProviderError("O chatbot Gemini está desativado. Confirme a elegibilidade da conta e configure AUTOWORK_GEMINI_ELEGIVEL=true no .env local.",
                            codigo="gemini_desativado")
    if not config.chave:
        raise ProviderError("A chave do Gemini não está configurada. Preencha GEMINI_API_KEY no .env local do AUTOWORK.",
                            codigo="chave_ausente")
    inicio = time.perf_counter()
    try:
        from google.genai import types
        sistema = next((m["content"] for m in mensagens if m["role"] == "system"), "")
        contents = [types.Content(role="model" if m["role"] == "assistant" else "user",
                    parts=[types.Part(text=m["content"])]) for m in mensagens if m["role"] in {"user", "assistant"}]
        for tentativa in range(2):
            try:
                resposta = _client(config.chave).models.generate_content(model=config.modelo, contents=contents,
                    config=types.GenerateContentConfig(system_instruction=sistema, max_output_tokens=512))
                texto = resposta.text
                if not isinstance(texto, str) or not texto.strip():
                    raise ProviderError("O Gemini não retornou texto para essa solicitação. Tente reformular a mensagem.", codigo="resposta_vazia_ou_bloqueada")
                return texto.strip()
            except ProviderError:
                raise
            except Exception as exc:
                erro = _traduzir_erro(exc)
                erro.tentativas = tentativa + 1
                logger.warning("Gemini: codigo=%s http=%s tentativa=%s", erro.codigo, erro.http_status, erro.tentativas)
                if tentativa == 0 and erro.http_status in {429, 500, 502, 503, 504}:
                    time.sleep(0.5)
                    continue
                raise erro from None
    except ProviderError:
        raise
    except Exception as exc:
        raise _traduzir_erro(exc) from None
    finally:
        logger.info("Latência Gemini: %.1f ms", (time.perf_counter()-inicio)*1000)
