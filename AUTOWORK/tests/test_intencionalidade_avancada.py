"""Casos locais: nenhuma chamada a provedores ou execução de ações."""
import pytest
from interpretador import interpretar

ALVOS = [("Chrome", "Google Chrome"), ("Firefox", "Firefox"),
         ("Spotify", "Spotify"), ("bloco de notas", "Bloco de notas"),
         ("calculadora", "Calculadora")]

@pytest.mark.parametrize("alvo,nome", ALVOS)
@pytest.mark.parametrize("modelo", ["Abra o {}", "abre o {}", "Por favor, abra o {}", "Pode abrir o {}", "Quero usar o {}. Abra o {}"])
def test_pedidos_conhecidos(alvo, nome, modelo):
    frase = modelo.format(alvo, alvo)
    resultado = interpretar(frase)
    assert resultado["tipo"] == "comando"
    assert resultado["acao"] == "abrir_app"
    assert resultado["parametros"]["nome"] == nome

@pytest.mark.parametrize("alvo,nome", ALVOS)
@pytest.mark.parametrize("modelo", ["Não abra o {}", "Nunca abra o {}", "Não quero abrir o {}", "Não precisa abrir o {}", "Jamais execute o {}"])
def test_negacoes_nao_executam(alvo, nome, modelo):
    assert interpretar(modelo.format(alvo))["tipo"] != "comando"

@pytest.mark.parametrize("alvo,nome", ALVOS)
@pytest.mark.parametrize("modelo", ["Como eu faço para abrir o {}?", "Como eu abro o {}?", "Você pode explicar como abrir o {}?", "Me ensine como abrir o {}", "O que significa abrir o {}?"])
def test_perguntas_nao_executam(alvo, nome, modelo):
    assert interpretar(modelo.format(alvo))["tipo"] == "conversa"

@pytest.mark.parametrize("alvo,nome", ALVOS)
@pytest.mark.parametrize("modelo", ["Eu estava pensando em abrir o {}", "Pensei em abrir o {}", "Se eu abrir o {}", "Caso eu abra o {}", "Suponha que eu abra o {}"])
def test_hipoteses_nao_executam(alvo, nome, modelo):
    assert interpretar(modelo.format(alvo))["tipo"] != "comando"
