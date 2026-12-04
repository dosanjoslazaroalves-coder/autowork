"""Operações dirigidas a HWND, com identidade de processo e confirmação observada."""
from __future__ import annotations

import contextvars
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass

from sistema_toke.contrato import montar
from sistema_toke.intencoes_interface import ACOES_JANELA, texto_chave

_GERENCIADOR = contextvars.ContextVar("gerenciador_janelas", default=None)


@dataclass(frozen=True)
class Janela:
    hwnd: int
    pid: int
    processo: str
    criado_em: float
    titulo: str
    classe: str
    rect: tuple
    estado: str
    executavel: str = ""

    @property
    def identidade(self):
        return (self.hwnd, self.pid, self.criado_em)


class AlvoInvalido(Exception):
    def __init__(self, status, mensagem):
        super().__init__(mensagem)
        self.status = status


class BackendWindows:
    """Win32 para janelas; UIA carregado apenas na percepção de controles."""

    def __init__(self):
        import win32gui
        import win32api
        import win32process
        import psutil
        self.gui, self.api, self.processos, self.psutil = win32gui, win32api, win32process, psutil

    def consultar(self, hwnd):
        from sistema_toke.verificador import CLASSES_DESKTOP
        if not self.gui.IsWindow(hwnd):
            return None
        try:
            classe = self.gui.GetClassName(hwnd)
            if classe in CLASSES_DESKTOP:
                return None
            _, pid = self.processos.GetWindowThreadProcessId(hwnd)
            p = self.psutil.Process(pid)
            if p.name().casefold() == "applicationframehost.exe":
                # Apps UWP possuem HWND de moldura em outro processo. O filho
                # CoreWindow identifica o aplicativo, sem confundir todas as UWP.
                filhos = set()
                def identificar(filho, _):
                    if self.gui.GetClassName(filho) == "Windows.UI.Core.CoreWindow":
                        _, filho_pid = self.processos.GetWindowThreadProcessId(filho)
                        if filho_pid != pid:
                            filhos.add(filho_pid)
                    return True
                self.gui.EnumChildWindows(hwnd, identificar, None)
                if len(filhos) == 1:
                    pid = filhos.pop()
                    p = self.psutil.Process(pid)
            with p.oneshot():
                nome, criado = p.name(), p.create_time()
                try:
                    exe = p.exe()
                except self.psutil.AccessDenied:
                    exe = ""
            from sistema_toke.leitor_interface import texto_seguro
            return Janela(int(hwnd), pid, nome, criado, texto_seguro(self.gui.GetWindowText(hwnd)), classe,
                          tuple(self.gui.GetWindowRect(hwnd)),
                          "minimizada" if self.gui.IsIconic(hwnd) else
                          "maximizada" if self.gui.GetWindowPlacement(hwnd)[1] == 3 else "normal", exe)
        except (self.psutil.Error, self.gui.error):
            return None

    def listar(self):
        janelas = []
        def adicionar(hwnd, _):
            if self.gui.IsWindowVisible(hwnd) and self.gui.GetWindowText(hwnd):
                janela = self.consultar(hwnd)
                if janela:
                    janelas.append(janela)
            return True
        self.gui.EnumWindows(adicionar, None)
        return janelas

    def ativa(self):
        return self.consultar(self.gui.GetForegroundWindow())

    def existe(self, hwnd):
        return bool(self.gui.IsWindow(hwnd))

    def monitores(self):
        infos = [self.api.GetMonitorInfo(m[0]) for m in self.api.EnumDisplayMonitors()]
        infos.sort(key=lambda m: (not bool(m["Flags"] & 1), m["Monitor"][0], m["Monitor"][1]))
        return [{"indice": i + 1, "area": tuple(m["Monitor"]), "util": tuple(m["Work"]),
                 "primario": bool(m["Flags"] & 1)} for i, m in enumerate(infos)]

    def operar(self, janela, acao, rect=None):
        hwnd = janela.hwnd
        if acao == "fechar_janela":
            self.gui.PostMessage(hwnd, 0x0010, 0, 0)  # WM_CLOSE: preserva diálogo de salvar
        elif acao in {"minimizar_janela", "maximizar_janela", "restaurar_janela"}:
            self.gui.ShowWindow(hwnd, {"minimizar_janela": 6, "maximizar_janela": 3,
                                       "restaurar_janela": 9}[acao])
        elif acao == "focar_janela":
            if janela.estado == "minimizada":
                self.gui.ShowWindow(hwnd, 9)
            self.gui.SetForegroundWindow(hwnd)
        elif rect is not None:
            self.gui.ShowWindow(hwnd, 9)
            x, y, r, b = rect
            self.gui.SetWindowPos(hwnd, 0, x, y, r - x, b - y, 0x0014)  # no activate/zorder
        else:
            raise ValueError("Operação de janela desconhecida")


_PROCESSOS = {
    "google chrome": {"chrome.exe"}, "microsoft edge": {"msedge.exe"},
    "microsoft word": {"winword.exe"}, "microsoft excel": {"excel.exe"},
    "microsoft powerpoint": {"powerpnt.exe"}, "visual studio code": {"code.exe"},
    "bloco de notas": {"notepad.exe"}, "calculadora": {"calculatorapp.exe", "calc.exe"},
    "explorador de arquivos": {"explorer.exe"}, "firefox": {"firefox.exe"},
    "brave": {"brave.exe"}, "opera": {"opera.exe"},
}


class GerenciadorJanelas:
    def __init__(self, contexto=None, backend=None, progresso=None, timeout=1.2, permitir_acao=None):
        from core.contexto_execucao import ContextoExecucao
        self.contexto = contexto or ContextoExecucao()
        self._backend = backend
        self.progresso = progresso or (lambda fase: None)
        self.timeout = timeout
        self.permitir_acao = permitir_acao or (lambda acao: True)

    @property
    def backend(self):
        if self._backend is None:
            self._backend = BackendWindows()
        return self._backend

    def _referencia(self, identidade):
        if not isinstance(identidade, dict):
            raise AlvoInvalido("alvo_nao_encontrado", "Não há referência recente para essa janela.")
        j = self.backend.consultar(identidade.get("hwnd", 0))
        if not j or j.identidade != (identidade.get("hwnd"), identidade.get("pid"), identidade.get("criado_em")):
            raise AlvoInvalido("alvo_nao_encontrado", "A referência à janela expirou. Informe o aplicativo novamente.")
        return j

    def resolver(self, alvo="janela_ativa"):
        self.progresso("IDENTIFICANDO_JANELA")
        if isinstance(alvo, dict):
            return self._referencia(alvo)
        ctx = self.contexto.snapshot()
        referencias = ctx.get("janelas_recentes", [])
        if alvo == "janela_ativa":
            j = self.backend.ativa()
            if not j:
                raise AlvoInvalido("alvo_nao_encontrado", "Nenhuma janela de aplicativo está ativa.")
            return j
        if alvo in {"ultimo_alvo", "janela_anterior", "ultimo_aberto", "ultima_minimizada", "outro"}:
            if alvo == "outro":
                ultimo = ctx.get("janela_alvo", {})
                candidatos = [r for r in referencias if r.get("hwnd") != ultimo.get("hwnd")]
                if len(candidatos) != 1:
                    raise AlvoInvalido("ambiguo", "Qual é o outro aplicativo? Informe o nome da janela.")
                return self._referencia(candidatos[0])
            chave = {"ultimo_alvo": "janela_alvo", "janela_anterior": "janela_anterior",
                     "ultimo_aberto": "janela_aberta", "ultima_minimizada": "janela_minimizada"}[alvo]
            return self._referencia(ctx.get(chave))
        from sistema_toke.catalogo.catalogo_app import resolver_nome_app
        nome = texto_chave(resolver_nome_app(str(alvo)) or alvo)
        if texto_chave(alvo) in {"navegador", "browser"}:
            processos = set().union(*[_PROCESSOS[n] for n in
                ("google chrome", "microsoft edge", "firefox", "brave", "opera")])
        else:
            processos = _PROCESSOS.get(nome, set())
        candidatos = []
        for j in self.backend.listar():
            if (j.processo.casefold() in processos if processos else
                    bool(nome) and (texto_chave(j.processo.removesuffix(".exe")) == nome or
                                    nome in texto_chave(j.titulo))):
                candidatos.append(j)
        if len(candidatos) > 1:
            raise AlvoInvalido("ambiguo", f"Há {len(candidatos)} janelas de {alvo}. Informe um título específico.")
        if not candidatos:
            raise AlvoInvalido("alvo_nao_encontrado", f"Nenhuma janela de {alvo} foi encontrada.")
        return candidatos[0]

    def _lembrar(self, j, acao):
        self.contexto.registrar_janela(asdict(j), acao)

    def _area(self, j):
        monitores = self.backend.monitores()
        def intersecao(m):
            a, b, c, d = m["area"]
            x, y, r, s = j.rect
            return max(0, min(c, r) - max(a, x)) * max(0, min(d, s) - max(b, y))
        if not monitores:
            raise AlvoInvalido("alvo_nao_encontrado", "Não foi possível identificar os monitores.")
        return max(monitores, key=intersecao), monitores

    def _retangulo(self, j, acao, p):
        monitor, monitores = self._area(j)
        x, y, r, b = j.rect
        largura, altura = r - x, b - y
        a, c, d, e = monitor["util"]
        if acao == "posicionar_janela":
            pos = p.get("posicao")
            if pos == "centro":
                largura, altura = min(largura, d-a), min(altura, e-c)
                x, y = a + (d-a-largura)//2, c + (e-c-altura)//2
            elif pos in {"esquerda", "direita"}:
                largura, altura = (d-a)//2, e-c
                x, y = (a if pos == "esquerda" else a + largura), c
            elif pos in {"superior", "inferior"}:
                largura, altura = d-a, (e-c)//2
                x, y = a, (c if pos == "superior" else c + altura)
            else:
                raise ValueError("Posição inválida")
        elif acao == "mover_janela":
            x, y = int(p["x"]), int(p["y"])
        elif acao == "redimensionar_janela":
            fator = float(p.get("fator", 1))
            if not 0.5 <= fator <= 2:
                raise ValueError("Fator de tamanho inválido")
            largura, altura = int(p.get("largura", largura*fator)), int(p.get("altura", altura*fator))
        elif acao == "transferir_janela":
            indice = int(p["monitor"])
            if indice == 0:
                indice = monitor["indice"] % len(monitores) + 1
            destino = next((m for m in monitores if m["indice"] == indice), None)
            if not destino:
                raise AlvoInvalido("alvo_nao_encontrado", "O monitor solicitado não está conectado.")
            a, c, d, e = destino["util"]
            x, y, largura, altura = a, c, min(largura, d-a), min(altura, e-c)
        if not 100 <= largura <= 16384 or not 80 <= altura <= 16384:
            raise ValueError("Dimensões inválidas")
        rect = (x, y, x+largura, y+altura)
        if not any(x >= m["util"][0] and y >= m["util"][1] and
                   x+largura <= m["util"][2] and y+altura <= m["util"][3] for m in monitores):
            raise ValueError("O retângulo deve caber na área útil de um monitor")
        return rect

    def _operacao(self, j, acao, p):
        atual = self._referencia(asdict(j))  # HWND reutilizado não pode receber a ordem
        rect = p.get("rect")
        if acao in {"posicionar_janela", "mover_janela", "redimensionar_janela", "transferir_janela"} and rect is None:
            rect = self._retangulo(atual, acao, p)
        self.progresso("EXECUTANDO")
        inicio_execucao = time.perf_counter()
        try:
            self.backend.operar(atual, acao, rect)
        except Exception:
            return montar(executado=True, confirmado=False,
                          mensagem="O Windows não confirmou a operação solicitada.", erro="operacao_nao_confirmada")
        self.progresso("VERIFICANDO_RESULTADO")
        execution_ms = (time.perf_counter()-inicio_execucao)*1000
        inicio = time.perf_counter()
        from sistema_toke.verificador import verificar_operacao_janela
        ok, depois = verificar_operacao_janela(self.backend, j, acao, rect, self.timeout)
        if ok:
            self._lembrar(depois or j, acao)
        return montar(executado=True, confirmado=ok,
                      mensagem=f"{acao.replace('_', ' ')}: resultado confirmado." if ok else
                      "Operação enviada, mas o resultado não foi confirmado. Verifique diálogos e limites do aplicativo.",
                      detalhes={"janela": asdict(depois or j), "rect_esperado": rect,
                                "execution_ms": execution_ms,
                                "verification_ms": (time.perf_counter()-inicio)*1000})

    def executar(self, acao, **p):
        inicio = time.perf_counter()
        resultados = []
        try:
            if acao not in ACOES_JANELA:
                raise ValueError("Ação fora do catálogo de janelas")
            permitidos = {"alvo", "alvos"} | {
                "mover_janela": {"x", "y"}, "redimensionar_janela": {"largura", "altura", "fator"},
                "posicionar_janela": {"posicao"}, "transferir_janela": {"monitor"},
                "focar_janela": {"abrir_se_ausente"},
                "ler_interface": {"modo", "selecionado", "opcoes", "resultado_calculadora"},
                "interagir_interface": {"nome", "tipo", "operacao"},
            }.get(acao, set())
            if set(p) - permitidos:
                raise ValueError("Parâmetro fora do contrato da ação")
            if acao == "consultar_monitores":
                monitores = self.backend.monitores()
                return montar(executado=False, confirmado=bool(monitores), mensagem=str(monitores), detalhes={"monitores": monitores})
            if acao == "consultar_janelas":
                janelas = self.backend.listar()
                ativa = self.backend.ativa()
                return montar(executado=False, confirmado=True,
                              mensagem="; ".join(j.titulo for j in janelas) or "Nenhuma janela aberta.",
                              detalhes={"janelas": [asdict(j) for j in janelas], "ativa": ativa.hwnd if ativa else None})
            alvos = p.get("alvos") or [p.get("alvo", "janela_ativa")]
            if not isinstance(alvos, list) or len(alvos) > 8 or not alvos:
                raise ValueError("Informe uma lista de até oito janelas")
            if alvos == ["ultimos_dois"]:
                alvos = self.contexto.snapshot().get("janelas_recentes", [])[-2:]
            try:
                janelas = [self.resolver(a) for a in alvos]
            except AlvoInvalido as exc:
                if (exc.status != "alvo_nao_encontrado" or acao != "focar_janela" or
                    p.get("abrir_se_ausente") is not True or len(alvos) != 1 or
                    alvos[0] in {"janela_ativa", "ultimo_alvo", "janela_anterior", "outro"}):
                    raise
                from sistema_toke.executor import executar
                from sistema_toke.catalogo.catalogo_app import resolver_nome_app
                nome = resolver_nome_app(alvos[0])
                if not nome:
                    raise exc
                if not self.permitir_acao("abrir_app"):
                    return montar(executado=False, confirmado=False,
                                  mensagem="A abertura de aplicativos está desativada em Plugins.")
                abertura = executar("abrir_app", nome=nome)
                if abertura.get("confirmado"):
                    nova = self.resolver(alvos[0])
                    self._lembrar(nova, "abrir_app")
                return abertura
            if len({j.identidade for j in janelas}) != len(janelas):
                raise AlvoInvalido("ambiguo", "Os alvos apontam para a mesma janela.")
            if len(janelas) > 1 and acao not in {"fechar_janela", "organizar_janelas"}:
                raise ValueError("A operação requer um único alvo")
            localizacao_ms = (time.perf_counter()-inicio)*1000
            j = janelas[0] if janelas else None
            if acao == "consultar_estado_janela":
                self._lembrar(j, acao)
                return montar(executado=False, confirmado=True, mensagem=f"{j.titulo}: {j.estado}.", detalhes={"janela": asdict(j)})
            if acao in {"ler_interface", "mapear_interface", "interagir_interface"}:
                from sistema_toke.leitor_interface import executar_isolado
                self.progresso("LENDO_CONTEUDO" if acao == "ler_interface" else "RECONHECENDO_INTERFACE")
                resultado = executar_isolado(j, acao, p)
                if resultado.get("confirmado"):
                    self._lembrar(j, acao)
                return resultado
            if acao == "organizar_janelas":
                if len(janelas) < 2 or len(janelas) > 8:
                    raise AlvoInvalido("ambiguo", "Informe entre dois e oito aplicativos para organizar.")
                area, _ = self._area(janelas[0])
                a, c, d, e = area["util"]
                rects = [(a+(d-a)*i//len(janelas), c, a+(d-a)*(i+1)//len(janelas), e) for i in range(len(janelas))]
                if any(r[2]-r[0] < 100 for r in rects):
                    raise ValueError("Área útil insuficiente para os aplicativos")
                operacoes = [(j, "posicionar_janela", {"rect": r}) for j, r in zip(janelas, rects)]
            else:
                if len(janelas) > 1 and acao != "fechar_janela":
                    raise ValueError("Apenas fechamento e organização aceitam múltiplos alvos")
                operacoes = [(j, acao, p) for j in janelas]
            for janela, operacao, params in operacoes:
                r = self._operacao(janela, operacao, params)
                resultados.append(r)
                if not r["confirmado"]:
                    break  # não continue uma sequência após diálogo ou resultado incerto
            confirmado = len(resultados) == len(operacoes) and all(r["confirmado"] for r in resultados)
            detalhes = {"resultados": resultados, "location_ms": localizacao_ms,
                        "operation_total_ms": (time.perf_counter()-inicio)*1000}
            if len(resultados) == 1:
                detalhes.update(resultados[0]["detalhes"])
            return montar(executado=any(r["executado"] for r in resultados), confirmado=confirmado,
                          mensagem=" ".join(r["mensagem"] for r in resultados), detalhes=detalhes)
        except AlvoInvalido as exc:
            r = montar(executado=False, confirmado=False, mensagem=str(exc), erro=exc.status)
            r["status"] = exc.status
            return r
        except (ValueError, KeyError, TypeError) as exc:
            return montar(executado=False, confirmado=False, mensagem=f"Parâmetros inválidos: {exc}", erro="parametros_invalidos")
        except Exception:
            # Não publique títulos/textos de exceções de provedores UIA.
            return montar(executado=any(r.get("executado") for r in resultados), confirmado=False,
                          mensagem="Não foi possível observar ou controlar a janela neste ambiente.", erro="backend_indisponivel")


@contextmanager
def usar_gerenciador(gerenciador):
    token = _GERENCIADOR.set(gerenciador)
    try:
        yield
    finally:
        _GERENCIADOR.reset(token)


def registrar_acoes(registrar):
    def criar(acao):
        def executar_acao(**parametros):
            return (_GERENCIADOR.get() or GerenciadorJanelas()).executar(acao, **parametros)
        return executar_acao
    for acao in ACOES_JANELA:
        registrar(acao, criar(acao), substituir=True)
