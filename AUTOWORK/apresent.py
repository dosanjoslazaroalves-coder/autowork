"""Apresentação com fallback determinístico."""
from conversa.chatbot import Chatbot

MENSAGEM_APRESENTACAO_FALLBACK = (
    "Olá! Eu sou o AUTOWORK, seu assistente pessoal de automação no Windows. "
    "Posso abrir e fechar aplicativos, gerenciar janelas e consultar informações."
)

class Apresentador:
    def __init__(self, modelo=None, url=None, timeout=None):
        self._chatbot = Chatbot()

    def apresentar(self, texto):
        resposta = self._chatbot.responder(texto)
        return resposta["mensagem"] if resposta["sucesso"] else MENSAGEM_APRESENTACAO_FALLBACK
