"""Validação funcional opt-in: python tests/validar_janelas_windows.py.

Cria três janelas próprias, exercita o pipeline real e grava apenas métricas
e verificações de conteúdo fictício. Fecha exclusivamente essas identidades.
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from sistema_toke.gerenciador_janelas import BackendWindows, GerenciadorJanelas
    from sistema_toke.leitor_interface import executar_isolado
    from interpretador import interpretar
    import metricas

    observador = metricas.observador()
    backend = BackendWindows()
    manager = GerenciadorJanelas(backend=backend)
    processos, janelas, resultados = [], [], []
    pasta = ROOT / "docs" / "validacao_janelas"
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        for i in range(3):
            titulo = f"AUTOWORK Teste {uuid4().hex[:8]} {i}"
            processo = subprocess.Popen([sys.executable, str(ROOT / "tests/windows_fixture.py"), titulo],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            processos.append(processo)
            fim = time.monotonic()+10
            while time.monotonic() < fim:
                # O launcher de venv no Windows pode criar outro PID para Python.
                candidatos = [j for j in backend.listar() if j.classe.startswith("AUTOWORKFixture") and j.titulo == titulo]
                if candidatos:
                    janelas.append(candidatos[0])
                    break
                if processo.poll() is not None:
                    raise RuntimeError(processo.stderr.read())
                time.sleep(0.1)
            else:
                raise RuntimeError("A janela de teste não abriu")
        from dataclasses import asdict

        def testar(cenario, acao, indice=0, **params):
            inicio = time.perf_counter()
            r = manager.executar(acao, alvo=asdict(janelas[indice]), **params)
            resultados.append({"cenario": cenario, "confirmado": r["confirmado"],
                               "executado": r["executado"], "erro": r.get("erro"),
                               "ms": (time.perf_counter()-inicio)*1000,
                               "metricas": {k: v for k, v in r["detalhes"].items() if k.endswith("_ms")}})
            return r

        backend.operar(janelas[1], "focar_janela")
        testar("fechamento_em_segundo_plano", "fechar_janela", indice=2)
        assert backend.consultar(janelas[0].hwnd) and backend.consultar(janelas[1].hwnd)
        for acao in ("minimizar_janela", "restaurar_janela", "maximizar_janela", "restaurar_janela", "focar_janela"):
            testar(acao, acao)
        testar("mover", "mover_janela", x=60, y=60)
        testar("redimensionar", "redimensionar_janela", largura=700, altura=500)
        testar("centralizar", "posicionar_janela", posicao="centro")
        r = manager.executar("organizar_janelas", alvos=[asdict(janelas[0]), asdict(janelas[1])])
        resultados.append({"cenario": "lado_a_lado", "confirmado": r["confirmado"], "detalhes": r["detalhes"]})
        # UIA precisa de uma janela restaurada e visível.
        testar("restaurar_para_leitura", "restaurar_janela")
        r = testar("leitura_uia", "ler_interface", modo="leitura_literal")
        resultados.append({"cenario": "conteudo_ficticio", "confirmado": "Total: 42" in r["mensagem"]})
        resultados.append({"cenario": "campo_protegido_omitido", "confirmado": "FICTICIO_NAO_PODE_SER_LIDO" not in str(r)})
        r = testar("mapear_uia", "mapear_interface")
        resultados.append({"cenario": "botao_identificado", "confirmado": any(e["nome"] == "Confirmar teste" for e in r["detalhes"].get("elementos", []))})
        testar("interacao_botao", "interagir_interface", nome="Confirmar teste", tipo="Button", operacao="clicar")
        manager._lembrar(backend.consultar(janelas[0].hwnd), "focar_janela")
        r = manager.executar("minimizar_janela", alvo="ultimo_alvo")
        resultados.append({"cenario": "contexto_pronome", "confirmado": r["confirmado"]})
        latencias = []
        for _ in range(50):
            for frase in ("Pode fechar o Chrome?", "Coloca o Word à esquerda", "Minimiza ele", "Leia o aviso que apareceu"):
                inicio = time.perf_counter()
                interpretar(frase)
                latencias.append((time.perf_counter()-inicio)*1000)
        relatorio = {"plataforma": sys.platform, "janelas_controladas": len(janelas),
                     "cenarios": resultados, "monitores": backend.monitores(),
                     "metricas": {"intencao_mediana_ms": statistics.median(latencias),
                                  "intencao_p95_ms": sorted(latencias)[int(len(latencias)*0.95)],
                                  "rss_bytes": observador.rss_bytes(), "cpu_processo_percent": observador.cpu_processo_percent()},
                     "sucesso": all(r["confirmado"] for r in resultados)}
        (pasta / "windows.json").write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"sucesso": relatorio["sucesso"], "cenarios": [(r["cenario"], r["confirmado"]) for r in resultados], "metricas": relatorio["metricas"]}, ensure_ascii=False))
        return 0 if relatorio["sucesso"] else 1
    finally:
        for j in janelas:
            atual = backend.consultar(j.hwnd)
            if atual and atual.identidade == j.identidade:
                backend.operar(atual, "fechar_janela")
        for p in processos:
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass  # não encerre aplicativos via kill


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(main())
