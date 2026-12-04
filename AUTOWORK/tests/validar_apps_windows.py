"""Leitura funcional em apps reais. Nunca reutiliza janelas pessoais abertas."""
from __future__ import annotations
import json
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import win32gui
    from dataclasses import asdict
    from core.servico_api import ServicoApi
    from sistema_toke.gerenciador_janelas import BackendWindows

    pasta = ROOT / "docs/validacao_janelas"
    pasta.mkdir(exist_ok=True, parents=True)
    arquivo = pasta / ("AUTOWORK_ficticio_"+uuid4().hex[:8]+".txt")
    arquivo.write_text("AUTOWORK: teste de leitura local.\nResultado fictício: 42.\n", encoding="utf-8")
    b = BackendWindows()
    servico = ServicoApi(tts_enabled=False)
    import interface.terminal
    interface.terminal.mostrar_resultado = lambda *args, **kwargs: None
    relatorio, criadas = [], []
    try:
        for app, executavel, argumento, processos in [
            ("Bloco de notas", "notepad.exe", str(arquivo), {"notepad.exe"}),
            ("Calculadora", "calc.exe", None, {"calculatorapp.exe", "calc.exe"}),
        ]:
            if "--calculadora" in sys.argv and app != "Calculadora":
                continue
            antes = b.listar()
            if any(j.processo.lower() in processos for j in antes):
                relatorio.append({"app": app, "status": "não testado", "motivo": "Aplicativo já aberto; janela pessoal preservada"})
                continue
            subprocess.Popen([executavel]+([argumento] if argumento else []))
            fim = time.monotonic()+12
            candidata = None
            ids = {j.hwnd for j in antes}
            while time.monotonic() < fim:
                novas = [j for j in b.listar() if j.hwnd not in ids and j.processo.lower() in processos]
                if len(novas) == 1 and (not argumento or arquivo.stem in novas[0].titulo):
                    candidata = novas[0]
                    break
                time.sleep(0.2)
            if not candidata:
                relatorio.append({"app": app, "status": "não testado", "motivo": "Não houve janela nova identificável com segurança"})
                continue
            time.sleep(1)
            estavel = [j for j in b.listar() if j.hwnd not in ids and j.processo.lower() in processos]
            if len(estavel) != 1:
                relatorio.append({"app": app, "status": "não testado", "motivo": "Janela de abertura transitória"})
                continue
            candidata = estavel[0]
            criadas.append(candidata)
            if app == "Calculadora":
                b.operar(candidata, "focar_janela")
                time.sleep(0.3)
                if b.ativa().identidade != candidata.identidade:
                    raise RuntimeError("Foco da calculadora não confirmado")
                import pyautogui
                pyautogui.write("6*7=", interval=0.1)
            inicio = time.perf_counter()
            frase = "Leia o resultado da calculadora" if app == "Calculadora" else "Leia o conteúdo do bloco de notas"
            resultado = servico.processar_comando(frase)
            relatorio.append({"app": app, "status": resultado["status"],
                              "conteudo_ficticio_confirmado": "42" in resultado.get("mensagem", ""),
                              "fonte": resultado.get("detalhes", {}).get("fonte"),
                              "processo": candidata.processo,
                              "janela_continuava_existindo": b.consultar(candidata.hwnd) is not None,
                              "ms": (time.perf_counter()-inicio)*1000,
                              "metricas": servico._orquestrador.ultima_metrica})
        destino = pasta / ("calculadora.json" if "--calculadora" in sys.argv else "apps.json")
        destino.write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(relatorio, ensure_ascii=False))
    finally:
        for j in criadas:
            atual = b.consultar(j.hwnd)
            if atual and atual.identidade == j.identidade:
                b.operar(atual, "fechar_janela")


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
