"""Contratos e falhas simuladas: não são evidência de funcionamento da API real."""
from unittest.mock import Mock, patch

import pytest

from conversa.chatbot import Chatbot
from conversa.historico import HistoricoConversa
from providers import gemini_client
from providers.configuracao import configuracao_gemini
from providers.exceptions import ProviderError


def habilitar(monkeypatch):
    monkeypatch.setenv("AUTOWORK_GEMINI_ELEGIVEL", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "chave-ficticia")


def test_dotenv_independe_do_diretorio_e_nao_expoe_chave(monkeypatch, tmp_path):
    arq = tmp_path / ".env"
    arq.write_text('GEMINI_API_KEY="ficticia-nao-imprimir"\nGEMINI_MODEL=gemini-3.1-flash-lite\nAUTOWORK_GEMINI_ELEGIVEL=true\n')
    monkeypatch.setenv("AUTOWORK_CONFIG_FILE", str(arq))
    for n in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "AUTOWORK_GEMINI_ELEGIVEL"):
        monkeypatch.delenv(n, raising=False)
    monkeypatch.chdir(tmp_path.parent)
    c = configuracao_gemini()
    assert c.chave == "ficticia-nao-imprimir" and c.habilitado
    assert "ficticia-nao-imprimir" not in repr(c)


def test_ambiente_vazio_tem_precedencia_ao_arquivo(monkeypatch, tmp_path):
    arq = tmp_path / ".env"
    arq.write_text("GEMINI_API_KEY=ficticia\nAUTOWORK_GEMINI_ELEGIVEL=true\n")
    monkeypatch.setenv("AUTOWORK_CONFIG_FILE", str(arq))
    assert not configuracao_gemini().chave
    assert not configuracao_gemini().habilitado


def test_runtime_local_empacotado_usa_configuracao_do_checkout(monkeypatch,tmp_path):
    import sys
    from providers.configuracao import arquivo_configuracao
    raiz=tmp_path/"AUTOWORK"
    for nome in ("core/servico_api.py","providers/gemini_client.py",".env"):
        p=raiz/nome;p.parent.mkdir(parents=True,exist_ok=True);p.write_text("")
    monkeypatch.delenv("AUTOWORK_CONFIG_FILE")
    monkeypatch.setattr(sys,"frozen",True,raising=False)
    monkeypatch.setattr(sys,"executable",str(raiz/"APP_AUTOWORK/.tmp/installed-runtime/autowork/autowork-api.exe"))
    assert arquivo_configuracao()==raiz/".env"


def test_chave_ausente_e_habilitacao_distintas(monkeypatch):
    with pytest.raises(ProviderError) as e:
        gemini_client.gerar([])
    assert e.value.codigo == "gemini_desativado"
    monkeypatch.setenv("AUTOWORK_GEMINI_ELEGIVEL", "true")
    with pytest.raises(ProviderError) as e:
        gemini_client.gerar([])
    assert e.value.codigo == "chave_ausente"


@pytest.mark.parametrize("http,codigo", [(400,"autenticacao_ou_requisicao_invalida"),
    (401,"autenticacao_ou_requisicao_invalida"), (403,"acesso_negado"), (404,"modelo_indisponivel"),
    (429,"limite_ou_cota"), (500,"servico_indisponivel"), (503,"servico_indisponivel")])
def test_erros_http_sem_expor_corpo_ou_credencial(monkeypatch, http, codigo, caplog):
    from google.genai.errors import APIError
    habilitar(monkeypatch)
    e = APIError(http, {"error": {"message": "SEGREDO_QUE_NAO_PODE_SAIR"}})
    cliente = Mock()
    cliente.models.generate_content.side_effect = e
    with patch.object(gemini_client, "_client", return_value=cliente), patch.object(gemini_client.time, "sleep"):
        with pytest.raises(ProviderError) as erro:
            gemini_client.gerar([{"role":"user","content":"teste"}])
    assert erro.value.codigo == codigo and erro.value.http_status == http
    assert "SEGREDO_QUE_NAO_PODE_SAIR" not in str(erro.value) + caplog.text
    assert cliente.models.generate_content.call_count == (2 if http in {429,500,503} else 1)


def test_recupera_apos_503_sem_duplicar_usuario(monkeypatch):
    from google.genai.errors import APIError
    habilitar(monkeypatch)
    cliente = Mock()
    cliente.models.generate_content.side_effect = [APIError(503,{"error":{"message":"indisponivel"}}),Mock(text="Olá")]
    with patch.object(gemini_client,"_client",return_value=cliente),patch.object(gemini_client.time,"sleep"):
        bot=Chatbot()
        r=bot.responder("Oi")
    assert r["sucesso"] and [m["role"] for m in bot._historico.mensagens] == ["system","user","assistant"]


def test_falha_preserva_historico_antes_da_truncagem():
    bot=Chatbot(max_history=2)
    with patch.object(gemini_client,"gerar",return_value="resposta"):
        bot.enviar("Primeira")
    antes=bot._historico.mensagens
    with patch.object(gemini_client,"gerar",side_effect=ProviderError("Sem rede",codigo="falha_conexao")):
        r=bot.responder("Segunda")
    assert not r["sucesso"] and r["erro"]["codigo"] == "falha_conexao"
    assert bot._historico.mensagens == antes


def test_janela_de_historico_nunca_comeca_com_modelo():
    h=HistoricoConversa(max_history=4)
    h.limpar("sistema")
    for i in range(6):
        h.adicionar("user",str(i));h.adicionar("assistant","resposta")
    h.adicionar("user","última")
    assert h.mensagens[1]["role"] == "user" and h.mensagens[-1]["content"] == "última"


def test_provedor_tem_roles_validos_e_modelo_existente(monkeypatch):
    habilitar(monkeypatch)
    cliente=Mock()
    cliente.models.generate_content.return_value=Mock(text="Teste")
    with patch.object(gemini_client,"_client",return_value=cliente):
        gemini_client.gerar([{"role":"system","content":"sistema"}, {"role":"user","content":"oi"},
                            {"role":"assistant","content":"olá"},{"role":"user","content":"continue"}])
    args=cliente.models.generate_content.call_args.kwargs
    assert [m.role for m in args["contents"]] == ["user","model","user"]
    assert args["model"] == "gemini-3.1-flash-lite"


def test_sem_retry_automatico_em_timeout(monkeypatch):
    from httpx import ReadTimeout
    habilitar(monkeypatch)
    cliente=Mock()
    cliente.models.generate_content.side_effect=ReadTimeout("SEGREDO")
    with patch.object(gemini_client,"_client",return_value=cliente):
        with pytest.raises(ProviderError) as e:
            gemini_client.gerar([{"role":"user","content":"teste"}])
    assert e.value.codigo == "timeout" and cliente.models.generate_content.call_count == 1
