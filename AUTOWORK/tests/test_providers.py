from unittest.mock import patch
import pytest
from providers.exceptions import ProviderError
from providers import groq_client, gemini_client
from conversa.chatbot import Chatbot


def test_groq_sem_chave(monkeypatch):
    monkeypatch.delenv('CHAVE_API_INTERPRETADOR', raising=False)
    with pytest.raises(ProviderError):
        groq_client.gerar('teste')


def test_gemini_bloqueado_mesmo_com_chave(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'ficticia')
    monkeypatch.delenv('AUTOWORK_GEMINI_ELEGIVEL', raising=False)
    with patch('providers.gemini_client._client') as cliente:
        with pytest.raises(ProviderError):
            gemini_client.gerar([])
        cliente.assert_not_called()


def test_chat_historico_e_falha():
    bot = Chatbot()
    with patch('providers.gemini_client.gerar', return_value='Olá'):
        assert bot.responder('Oi')['sucesso']
    with patch('providers.gemini_client.gerar', side_effect=ProviderError):
        assert not bot.responder('Outra')['sucesso']
    assert [m['content'] for m in bot._historico.mensagens[1:]] == ['Oi', 'Olá']


def test_resolvedor_rejeita_campos_extras():
    from sistema_toke.resolvedor_ia import interpretar_com_ia
    with patch("providers.groq_client.gerar", return_value='{"intencao":"abrir_app","alvo":"chrome","confianca":0.9,"extra":true}'):
        assert interpretar_com_ia("abra o chrome") is None


def test_plano_rejeita_acao_inventada():
    from sist_comd_complex.interpretador_complex import _interpretar_sequencia_com_groq
    resposta = '{"etapas":[{"acao":"executar_codigo","alvo":"x","dependencias":[]},{"acao":"abrir_app","alvo":"chrome","dependencias":[]}]}'
    with patch("providers.groq_client.gerar", return_value=resposta):
        assert _interpretar_sequencia_com_groq("teste") is None
