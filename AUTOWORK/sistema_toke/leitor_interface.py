"""Percepção UIA sob demanda, em processo descartável com prazo limitado.

Somente dados filtrados deixam o processo. Nenhum texto da tela vira comando.
OCR automático é recusado: sem árvore acessível não há prova de ausência de
campos protegidos no retângulo da captura.
"""
from __future__ import annotations

import json
import subprocess
import sys
import re
import time
from collections import deque
from dataclasses import asdict

from sistema_toke.contrato import montar
from sistema_toke.intencoes_interface import texto_chave

_CREDENCIAL = re.compile(
    r"(?:senha|password|passwd|passphrase|token|secret|segredo|credential|credencial|"
    r"api[ _-]?key|chave[ _-]?(?:api|privada)|authorization|bearer|cookie|"
    r"-----BEGIN .*PRIVATE KEY|\b(?:sk|ghp|gho|xox[baprs])[-_][\w-]+|"
    r"\beyJ[\w-]+\.[\w-]+\.[\w-]+|\b[A-Za-z0-9+/=_-]{32,}\b)", re.I)


def texto_seguro(texto):
    """Redige linhas sensíveis e limita volume antes de IPC, logs ou voz."""
    conteudo = str(texto or "")
    # A credencial pode estar na linha seguinte ao rótulo. Redija o bloco inteiro.
    return "[conteúdo protegido]" if _CREDENCIAL.search(conteudo) else conteudo[:12000]


def _protegido(controle):
    try:
        # Falha em consultar a proteção é fail-closed, inclusive para descendentes.
        return bool(controle.element_info.element.CurrentIsPassword)
    except Exception:
        return True


def _propriedades(controle, caminho):
    info = controle.element_info
    nome = texto_seguro(info.name)
    return {"caminho": caminho, "nome": nome, "tipo": info.control_type,
            "automation_id": texto_seguro(info.automation_id),
            "habilitado": bool(controle.is_enabled()), "visivel": bool(controle.is_visible()),
            "selecionado": _selecionado(controle), "protegido": False}


def _selecionado(controle):
    try:
        return bool(controle.is_selected())
    except Exception:
        try:
            return bool(controle.get_toggle_state())
        except Exception:
            return False


def _explorar(raiz, limite=300, profundidade=12, prazo=2.5):
    fila = deque([(raiz, "0", 0)])
    elementos, controles, textos = [], [], []
    fim = time.monotonic() + prazo
    truncado, protegidos = False, False
    while fila and len(elementos) < limite and time.monotonic() < fim:
        controle, caminho, nivel = fila.popleft()
        if _protegido(controle):
            protegidos = True
            continue
        try:
            props = _propriedades(controle, caminho)
            # Campos rotulados como credenciais também são protegidos mesmo
            # quando o provedor não implementa IsPassword corretamente.
            if _CREDENCIAL.search(str(controle.element_info.name) + " " + str(controle.element_info.automation_id)):
                protegidos = True
                continue
            elementos.append(props)
            controles.append(controle)
            if props["visivel"]:
                if props["nome"]:
                    textos.append(props["nome"])
                if props["tipo"] in {"Edit", "Document", "Text"}:
                    if _protegido(controle):
                        continue
                    try:
                        textos.append(texto_seguro(controle.iface_text.DocumentRange.GetText(12000)))
                    except Exception:
                        try:
                            textos.append(texto_seguro(controle.get_value()))
                        except Exception:
                            pass
            if nivel < profundidade:
                for i, filho in enumerate(controle.children()[:limite]):
                    fila.append((filho, f"{caminho}.{i}", nivel+1))
            elif controle.children():
                truncado = True
        except Exception:
            truncado = True
    truncado = truncado or bool(fila)
    return elementos, controles, list(dict.fromkeys(t for t in textos if t.strip())), truncado, protegidos


def _leitura(raiz, elementos, controles, textos, p):
    if p.get("selecionado"):
        textos = []
        for props, controle in zip(elementos, controles):
            try:
                selecao = controle.iface_text.GetSelection()
                for i in range(min(selecao.Length, 16)):
                    textos.append(texto_seguro(selecao.GetElement(i).GetText(12000)))
            except Exception:
                if props["selecionado"]:
                    textos.append(props["nome"])
    elif p.get("opcoes"):
        textos = [e["nome"] + (" (desabilitado)" if not e["habilitado"] else "")
                  for e in elementos if e["visivel"] and e["tipo"] in {
                      "Button", "MenuItem", "TabItem", "ListItem", "CheckBox", "RadioButton", "ComboBox"}]
    # Em uma calculadora, priorize o controle de resultado, sem os botões.
    elif p.get("resultado_calculadora"):
        textos = [e["nome"] for e in elementos if re.search(
            r"(?:CalculatorResults|resultado|display|result)", e["automation_id"] + " " + e["nome"], re.I)]
    conteudo = texto_seguro("\n".join(dict.fromkeys(t for t in textos if t.strip())))
    if not conteudo or conteudo.strip() == "[conteúdo protegido]":
        return montar(executado=False, confirmado=False,
                      mensagem="Não encontrei texto acessível. OCR automático não foi usado porque a área pode conter dados protegidos.", erro="sem_conteudo")
    modo = p.get("modo", "leitura_literal")
    if modo not in {"leitura_literal", "resumo", "explicacao"}:
        raise ValueError("Modo de leitura inválido")
    if modo != "leitura_literal":
        from conversa.chatbot import Chatbot
        chatbot = Chatbot()
        resposta = chatbot.interpretar_interface(conteudo, modo)
        if not resposta:
            return montar(executado=False, confirmado=False,
                          mensagem="Conteúdo extraído, mas a interpretação local está indisponível. Você pode pedir a leitura literal.", erro="ollama_indisponivel")
        conteudo = texto_seguro(resposta)
    detalhes = {"fonte": "uia", "modo": modo, "caracteres": len(conteudo)}
    if modo != "leitura_literal":
        detalhes.update(chatbot.ultima_metrica_interface)
    return montar(executado=False, confirmado=True, mensagem=conteudo, detalhes=detalhes)


def _interagir(raiz, elementos, controles, p, textos=()):
    nome, tipo = texto_chave(p.get("nome", "")), p.get("tipo")
    if not nome or len(nome) > 200:
        raise ValueError("Nome de controle inválido")
    candidatos = [(e, c) for e, c in zip(elementos, controles)
                  if texto_chave(e["nome"]) == nome and (not tipo or e["tipo"] == tipo) and e["visivel"]]
    if len(candidatos) != 1:
        r = montar(executado=False, confirmado=False,
                   mensagem="Há vários controles com esse nome." if candidatos else "Controle não encontrado.",
                   erro="ambiguo" if candidatos else "alvo_nao_encontrado")
        r["status"] = r["erro"]
        return r
    props, controle = candidatos[0]
    if p.get("operacao") == "propriedades":
        return montar(executado=False, confirmado=True, mensagem=str(props), detalhes={"controle": props})
    if not props["habilitado"] or _protegido(controle):
        return montar(executado=False, confirmado=False, mensagem="O controle está desabilitado ou protegido.")
    operacao = p.get("operacao")
    if operacao not in {"clicar", "selecionar", "expandir"}:
        raise ValueError("Operação de controle inválida")
    try:
        if operacao == "expandir":
            controle.expand()
        elif operacao == "selecionar":
            if props["tipo"] == "CheckBox":
                if not controle.get_toggle_state():
                    controle.toggle()
            else:
                controle.select()
        else:
            try:
                from pywinauto.uia_defines import NoPatternInterfaceError
                controle.invoke()
            except (AttributeError, NotImplementedError, NoPatternInterfaceError):
                # Coordenada calculada do controle, nunca uma posição fixa.
                raiz.set_focus()
                import pyautogui
                r = controle.rectangle()
                if not controle.is_visible() or not controle.is_enabled():
                    raise ValueError("O controle mudou antes do clique")
                pyautogui.click((r.left+r.right)//2, (r.top+r.bottom)//2)
    except Exception:
        return montar(executado=True, confirmado=False, mensagem="A interação não pôde ser confirmada.")
    fim, mudou = time.monotonic()+0.6, False
    while time.monotonic() < fim:
        depois, _, textos_depois, _, _ = _explorar(raiz, prazo=0.3)
        mudou = depois != elementos or textos_depois != list(textos)
        if mudou:
            break
        time.sleep(0.04)
    return montar(executado=True, confirmado=mudou,
                  mensagem="Mudança de interface observada após a interação." if mudou else
                  "Interação enviada, sem mudança observável; resultado não confirmado.")


def _worker(conexao, identidade, acao, p):
    try:
        import pythoncom
        pythoncom.CoInitialize()
        from pywinauto import Desktop
        from sistema_toke.gerenciador_janelas import BackendWindows
        backend = BackendWindows()
        janela = backend.consultar(identidade["hwnd"])
        if not janela or janela.identidade != (identidade["hwnd"], identidade["pid"], identidade["criado_em"]):
            raise ValueError("Referência expirada")
        raiz = Desktop(backend="uia").window(handle=janela.hwnd).wrapper_object()
        inicio = time.perf_counter()
        elementos, controles, textos, truncado, protegidos = _explorar(raiz)
        extracao_ms = (time.perf_counter()-inicio)*1000
        if acao == "ler_interface":
            resultado = _leitura(raiz, elementos, controles, textos, p)
        elif acao == "mapear_interface":
            resultado = montar(executado=False, confirmado=bool(elementos),
                               mensagem="\n".join(f"{e['tipo']}: {e['nome']}" for e in elementos)[:12000],
                               detalhes={"elementos": elementos, "truncado": truncado, "protegidos_omitidos": protegidos})
        elif acao == "interagir_interface":
            resultado = _interagir(raiz, elementos, controles, p, textos)
        else:
            raise ValueError("Ação inválida")
        resultado["detalhes"]["interface_ms"] = (time.perf_counter()-inicio)*1000
        resultado["detalhes"]["uia_extraction_ms"] = extracao_ms
        resultado["detalhes"]["truncado"] = truncado
        conexao.send(resultado)
    except Exception:
        conexao.send(montar(executado=acao == "interagir_interface", confirmado=False,
                            mensagem="A interface não disponibilizou conteúdo acessível com segurança.", erro="uia_indisponivel"))
    finally:
        conexao.close()
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass


def executar_isolado(janela, acao, parametros, timeout=None):
    # Um entrypoint dedicado não reimporta api.py, que mantém locks de perfil.
    from pathlib import Path
    comando = [sys.executable, "--autowork-uia-worker"] if getattr(sys, "frozen", False) else [
        sys.executable, "-m", "sistema_toke.leitor_interface"]
    processo = subprocess.Popen(comando, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
        cwd=str(Path(__file__).resolve().parents[1]),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    inicio = time.perf_counter()
    prazo = timeout or (18 if parametros.get("modo") in {"resumo", "explicacao"} else 6)
    try:
        saida, _ = processo.communicate(json.dumps({"janela": asdict(janela), "acao": acao,
                                                   "parametros": parametros}), timeout=prazo)
        resultado = json.loads(saida)
        resultado["detalhes"]["perception_total_ms"] = (time.perf_counter()-inicio)*1000
        return resultado
    except subprocess.TimeoutExpired:
        processo.kill()  # somente o worker próprio, nunca o aplicativo alvo
        processo.communicate()
        return montar(executado=acao == "interagir_interface", confirmado=False,
                      mensagem="O reconhecimento excedeu o tempo limite; resultado não confirmado.", erro="timeout_interface")
    except (ValueError, KeyError, TypeError):
        return montar(executado=acao == "interagir_interface", confirmado=False,
                      mensagem="O reconhecimento não retornou evidência válida.", erro="worker_indisponivel")
    finally:
        for fluxo in (processo.stdin, processo.stdout):
            if fluxo:
                fluxo.close()


def main_worker():
    class Saida:
        def send(self, resultado):
            sys.stdout.write(json.dumps(resultado, ensure_ascii=True))
            sys.stdout.flush()

        def close(self):
            pass
    dados = json.loads(sys.stdin.read(20000))
    _worker(Saida(), dados["janela"], dados["acao"], dados["parametros"])


if __name__ == "__main__":
    main_worker()
