"""Invariantes de alvo, negação, contexto, estado e percepção segura."""
from dataclasses import replace, asdict
from unittest.mock import Mock, patch

import pytest

from core.contexto_execucao import ContextoExecucao
from interpretador import interpretar
from sistema_toke.gerenciador_janelas import GerenciadorJanelas, Janela, usar_gerenciador
from sistema_toke.contrato import interpretar_retorno_acao
from sistema_toke.leitor_interface import texto_seguro, _explorar


class WindowsSimulado:
    def __init__(self):
        self.janelas = {
            10: Janela(10, 100, "chrome.exe", 1, "Documento - Google Chrome", "Chrome", (0, 0, 800, 600), "normal"),
            20: Janela(20, 200, "winword.exe", 2, "Teste - Word", "Word", (0, 0, 800, 600), "normal"),
            30: Janela(30, 300, "excel.exe", 3, "Teste - Excel", "Excel", (0, 0, 800, 600), "normal"),
        }
        self.foco, self.operacoes, self.salvar = 20, [], False

    def listar(self):
        return list(self.janelas.values())

    def consultar(self, hwnd):
        return self.janelas.get(hwnd)

    def existe(self, hwnd):
        return hwnd in self.janelas

    def ativa(self):
        return self.consultar(self.foco)

    def monitores(self):
        return [{"indice": 1, "area": (0, 0, 1920, 1080), "util": (0, 0, 1920, 1040), "primario": True},
                {"indice": 2, "area": (-1280, 0, 0, 1024), "util": (-1280, 0, 0, 984), "primario": False}]

    def operar(self, janela, acao, rect=None):
        self.operacoes.append((janela.hwnd, acao, rect))
        if acao == "fechar_janela":
            if not self.salvar:
                del self.janelas[janela.hwnd]
        elif acao == "focar_janela":
            self.foco = janela.hwnd
        elif rect:
            self.janelas[janela.hwnd] = replace(janela, rect=rect, estado="normal")
        else:
            self.janelas[janela.hwnd] = replace(janela, estado={"minimizar_janela": "minimizada", "maximizar_janela": "maximizada", "restaurar_janela": "normal"}[acao])


@pytest.fixture
def ambiente():
    backend = WindowsSimulado()
    return GerenciadorJanelas(backend=backend, timeout=0.01), backend


@pytest.mark.parametrize("frase,acao,alvo", [
    ("Fecha o Chrome", "fechar_janela", "Google Chrome"),
    ("Você pode fechar o Chrome?", "fechar_janela", "Google Chrome"),
    ("Pode fechar o navegador?", "fechar_janela", "navegador"),
    ("Quero que você feche o navegador", "fechar_janela", "navegador"),
    ("Encerra aquela janela do Chrome", "fechar_janela", "Google Chrome"),
    ("Não preciso mais do Chrome, fecha ele", "fechar_janela", "Google Chrome"),
    ("Feche o Excel, mas não feche o Chrome", "fechar_janela", "Microsoft Excel"),
    ("Encerra o Excel, mas deixa o Word aberto", "fechar_janela", "Microsoft Excel"),
    ("Minimiza o crome", "minimizar_janela", "Google Chrome"),
    ("Esconde essa janela", "minimizar_janela", "janela_ativa"),
    ("Tira o Chrome da minha frente", "minimizar_janela", "Google Chrome"),
    ("Coloca o Word em segundo plano", "minimizar_janela", "Microsoft Word"),
    ("Diminui essa janela para a barra de tarefas", "minimizar_janela", "janela_ativa"),
    ("Restaura o navegador", "restaurar_janela", "navegador"),
    ("Volta com a janela do Chrome", "restaurar_janela", "Google Chrome"),
    ("Mostra novamente o Excel", "restaurar_janela", "Microsoft Excel"),
    ("Volta essa janela para o tamanho normal", "restaurar_janela", "janela_ativa"),
    ("Desfaz a maximização", "restaurar_janela", "janela_ativa"),
    ("Recupera a janela que você minimizou", "restaurar_janela", "ultima_minimizada"),
    ("Quero continuar usando o VS Code", "focar_janela", "Visual Studio Code"),
    ("Traz o Word para frente", "focar_janela", "Microsoft Word"),
    ("Mostra o Excel", "focar_janela", "Microsoft Excel"),
    ("Muda para aquela janela do PowerPoint", "focar_janela", "Microsoft PowerPoint"),
    ("Coloca o Chrome do lado direito", "posicionar_janela", "Google Chrome"),
    ("Move o Word para esquerda", "posicionar_janela", "Microsoft Word"),
    ("Centraliza essa janela", "posicionar_janela", "janela_ativa"),
    ("Joga o navegador para o segundo monitor", "transferir_janela", "navegador"),
    ("Deixa essa janela maior", "redimensionar_janela", "janela_ativa"),
    ("Agora coloca o outro do lado direito", "posicionar_janela", "outro"),
    ("Minimiza ele", "minimizar_janela", "ultimo_alvo"),
    ("Leia o texto dessa janela", "ler_interface", "janela_ativa"),
    ("O que está escrito nessa mensagem?", "ler_interface", "janela_ativa"),
    ("Explique essa mensagem de erro", "ler_interface", "janela_ativa"),
    ("Explica essa mensagem de erro", "ler_interface", "janela_ativa"),
    ("Resuma o conteúdo do aplicativo que estou usando", "ler_interface", "janela_ativa"),
    ("Leia o resultado da calculadora", "ler_interface", "Calculadora"),
    ("Quais opções estão disponíveis nessa janela?", "ler_interface", "janela_ativa"),
])
def test_variacoes_deterministicas(frase, acao, alvo):
    with patch("sistema_toke.resolvedor_ia.interpretar_com_ia", side_effect=AssertionError("IA desnecessária")):
        resultado = interpretar(frase)
    assert resultado["tipo"] == "comando", resultado
    assert resultado["acao"] == acao
    assert resultado["parametros"].get("alvo") == alvo


@pytest.mark.parametrize("frase", ["Não feche o Chrome", "Nunca minimize essa janela", "Não feche o Chrome e o Word",
    "Como eu fecho o Chrome?", "Você pode explicar como fechar o Chrome?", "Se eu fechar o Chrome",
    "fechar a melancia", "Não restaure a janela", "Sem fechar o Word, feche o Chrome"])
def test_negativas_nao_executam(frase):
    assert interpretar(frase)["tipo"] != "comando"


def test_fecha_alvo_em_segundo_plano(ambiente):
    manager, backend = ambiente
    r = manager.executar("fechar_janela", alvo="Chrome")
    assert r["confirmado"]
    assert 10 not in backend.janelas and 20 in backend.janelas and backend.foco == 20


def test_dialogo_salvar_nao_e_sucesso(ambiente):
    manager, backend = ambiente
    backend.salvar = True
    r = manager.executar("fechar_janela", alvo="Chrome")
    assert r["executado"] and not r["confirmado"]
    assert 10 in backend.janelas


def test_prevalida_todos_alvos(ambiente):
    manager, backend = ambiente
    r = manager.executar("fechar_janela", alvos=["Chrome", "app inexistente"])
    assert not r["executado"] and not backend.operacoes


def test_ambiguidade_nao_escolhe_primeiro(ambiente):
    manager, backend = ambiente
    backend.janelas[40] = replace(backend.janelas[10], hwnd=40)
    r = manager.executar("fechar_janela", alvo="Chrome")
    assert interpretar_retorno_acao(r)["status"] == "ambiguo"
    assert not backend.operacoes


def test_contexto_outro_pronome_e_referencia_expirada(ambiente):
    manager, backend = ambiente
    manager._lembrar(backend.janelas[10], "abrir_app")
    manager._lembrar(backend.janelas[20], "abrir_app")
    assert manager.executar("posicionar_janela", alvo="Word", posicao="esquerda")["confirmado"]
    assert manager.executar("posicionar_janela", alvo="outro", posicao="direita")["confirmado"]
    assert backend.operacoes[-1][0] == 10
    assert manager.executar("minimizar_janela", alvo="ultimo_alvo")["confirmado"]
    assert backend.janelas[10].estado == "minimizada"
    backend.janelas[10] = replace(backend.janelas[10], criado_em=999)
    r = manager.executar("fechar_janela", alvo="ultimo_alvo")
    assert r["erro"] == "alvo_nao_encontrado" and not r["executado"]


def test_organizar_e_transferir_usa_area_util(ambiente):
    manager, backend = ambiente
    assert manager.executar("organizar_janelas", alvos=["Chrome", "Word"])["confirmado"]
    assert backend.janelas[10].rect == (0, 0, 960, 1040)
    assert backend.janelas[20].rect == (960, 0, 1920, 1040)
    assert manager.executar("transferir_janela", alvo="Word", monitor=2)["confirmado"]
    assert backend.janelas[20].rect == (-1280, 0, -320, 984)


@pytest.mark.parametrize("acao,p", [("minimizar_janela", {}), ("restaurar_janela", {}),
    ("maximizar_janela", {}), ("focar_janela", {}), ("mover_janela", {"x": 50, "y": 60}),
    ("redimensionar_janela", {"largura": 900, "altura": 700})])
def test_operacoes_verificadas(ambiente, acao, p):
    manager, _ = ambiente
    assert manager.executar(acao, alvo="Chrome", **p)["confirmado"]


def test_conteudo_protegido_omitido_e_nao_transmitido():
    assert "abc123" not in texto_seguro("senha: abc123")
    assert "segredo" not in texto_seguro("token=segredo")
    assert "abc123" not in texto_seguro("Senha:\nabc123")
    protegido = Mock()
    protegido.element_info.element.CurrentIsPassword = True
    elementos, _, textos, _, _ = _explorar(protegido)
    assert elementos == textos == []
    protegido.children.assert_not_called()
    protegido.window_text.assert_not_called()


def test_leitura_literal_nao_chama_ia():
    from sistema_toke.leitor_interface import _leitura
    with patch("conversa.chatbot.Chatbot.interpretar_interface", side_effect=AssertionError("IA indevida")):
        r = _leitura(None, [], [], ["Teste local"], {"modo": "leitura_literal"})
    assert r["confirmado"] and r["mensagem"] == "Teste local"


def test_contexto_nao_armazena_textos_de_tela():
    contexto = ContextoExecucao()
    contexto.registrar_acao("ler_interface", {}, {"confirmado": True, "mensagem": "conteúdo da tela", "detalhes": {"texto": "conteúdo"}})
    assert "conteúdo" not in str(contexto.snapshot())


def test_executor_preserva_alvo_e_status(ambiente):
    from sistema_toke.executor import executar, REGISTRO_ACOES
    from sistema_toke.gerenciador_janelas import registrar_acoes
    backup = dict(REGISTRO_ACOES)
    try:
        registrar_acoes(lambda n, f, **kw: REGISTRO_ACOES.update({n: f}))
        manager, backend = ambiente
        with usar_gerenciador(manager):
            r = executar("fechar_janela", alvo="nao existe")
        assert r["status"] == "alvo_nao_encontrado" and not backend.operacoes
    finally:
        REGISTRO_ACOES.clear()
        REGISTRO_ACOES.update(backup)


@pytest.mark.parametrize("frase", ["Fecha o Chrome ou o Word", "Fecha ele, mas não feche o Chrome",
    "Fecha o navegador, mas não feche o Chrome", "Fecha o Chrome, mas não feche o navegador",
    "Fecha o Chrome e o programa desconhecido"])
def test_restricoes_nao_podem_ser_descartadas(frase):
    assert interpretar(frase)["tipo"] != "comando"


def test_alvo_explicito_por_titulo_e_abertura_condicional():
    r = interpretar('Leia o texto da janela "AUTOWORK conteúdo fictício"')
    assert r["parametros"]["alvo"] == "autowork conteudo ficticio"
    r = interpretar("Mostre o Chrome se não estiver aberto")
    assert r["acao"] == "focar_janela" and r["parametros"]["abrir_se_ausente"]


def test_contrato_rejeita_parametros_inesperados(ambiente):
    manager, backend = ambiente
    r = manager.executar("minimizar_janela", alvo="Chrome", _acao="fechar_janela")
    assert not r["executado"] and not backend.operacoes


@pytest.mark.parametrize("dados", [{"acao": "fechar_janela"}, {"acao": "focar_janela", "codigo": "x"},
    {"acao": "executar_python"}, {"acao": ["focar_janela"]}])
def test_ollama_nao_pode_ampliar_contrato(monkeypatch, dados):
    import json
    from providers.ollama_local import resolver_intencao
    monkeypatch.setenv("AUTOWORK_OLLAMA_MODEL", "modelo-ficticio")
    resposta = Mock(content=b"{}", is_redirect=False)
    resposta.json.return_value = {"message": {"content": json.dumps(dados)}}
    with patch("requests.Session") as session:
        session.return_value.post.return_value = resposta
        assert resolver_intencao("Retome o Chrome") is None


def test_fallback_local_ancora_alvo_do_usuario(monkeypatch):
    from providers.ollama_local import resolver_intencao
    monkeypatch.setenv("AUTOWORK_OLLAMA_MODEL", "modelo-ficticio")
    resposta = Mock(content=b"{}", is_redirect=False)
    resposta.json.return_value = {"message": {"content": '{"acao":"focar_janela"}'}}
    with patch("requests.Session") as session:
        session.return_value.post.return_value = resposta
        r = resolver_intencao("Retome o Chrome")
    assert r["parametros"] == {"alvo": "Google Chrome"}


def test_falha_de_inspecao_nao_confirma_fechamento(ambiente):
    from sistema_toke.verificador import verificar_operacao_janela
    manager, backend = ambiente
    j = backend.janelas[10]
    with patch.object(backend, "consultar", return_value=None):
        confirmado, _ = verificar_operacao_janela(backend, j, "fechar_janela", timeout=0)
    assert not confirmado


def test_fecha_multiplos_alvos_preservando_outro(ambiente):
    manager, backend = ambiente
    r = manager.executar("fechar_janela", alvos=["Chrome", "Excel"])
    assert r["confirmado"]
    assert set(backend.janelas) == {20} and backend.foco == 20


def test_consultas_nao_manipulam_janelas(ambiente):
    manager, backend = ambiente
    assert len(manager.executar("consultar_janelas")["detalhes"]["janelas"]) == 3
    assert manager.executar("consultar_estado_janela", alvo="Chrome")["confirmado"]
    assert len(manager.executar("consultar_monitores")["detalhes"]["monitores"]) == 2
    assert not backend.operacoes


def test_abertura_condicional_reutiliza_aplicativo_existente(ambiente):
    manager, _ = ambiente
    with patch("sistema_toke.executor.executar", side_effect=AssertionError("Não deve abrir outra janela")):
        r = manager.executar("focar_janela", alvo="Chrome", abrir_se_ausente=True)
    assert r["confirmado"]


def test_abertura_condicional_usa_executor_validado(ambiente):
    manager, backend = ambiente
    janela = backend.janelas.pop(10)
    def abrir(acao, **p):
        assert acao == "abrir_app" and p == {"nome": "Google Chrome"}
        backend.janelas[10] = janela
        return {"executado": True, "confirmado": True, "status": "sucesso"}
    with patch("sistema_toke.executor.executar", side_effect=abrir) as executar:
        r = manager.executar("focar_janela", alvo="Chrome", abrir_se_ausente=True)
    assert r["confirmado"] and executar.call_count == 1


def test_abertura_condicional_respeita_plugin_desativado(ambiente):
    manager, backend = ambiente
    backend.janelas.pop(10)
    manager.permitir_acao = lambda acao: False
    with patch("sistema_toke.executor.executar", side_effect=AssertionError("Abertura não autorizada")):
        r = manager.executar("focar_janela", alvo="Chrome", abrir_se_ausente=True)
    assert not r["executado"] and not r["confirmado"]


def test_resumo_sem_modelo_nao_envia_conteudo_externo(monkeypatch):
    from sistema_toke.leitor_interface import _leitura
    monkeypatch.delenv("AUTOWORK_OLLAMA_MODEL", raising=False)
    with patch("requests.Session", side_effect=AssertionError("Não deve enviar conteúdo")):
        r = _leitura(None, [], [], ["Conteúdo fictício"], {"modo": "resumo"})
    assert not r["confirmado"] and r["erro"] == "ollama_indisponivel"


def test_timeout_encerra_apenas_worker_proprio(ambiente):
    import subprocess
    from sistema_toke.leitor_interface import executar_isolado
    _, backend = ambiente
    worker = Mock()
    worker.communicate.side_effect = [subprocess.TimeoutExpired("worker", .01), ("", "")]
    with patch("sistema_toke.leitor_interface.subprocess.Popen", return_value=worker):
        r = executar_isolado(backend.janelas[10], "ler_interface", {}, timeout=.01)
    assert not r["confirmado"] and not r["executado"]
    assert r["erro"] == "timeout_interface"
    worker.kill.assert_called_once()
    assert not backend.operacoes
