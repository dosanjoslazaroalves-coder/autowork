"""Chrome/Edge com perfis descartáveis e HTML local; não reutiliza perfil pessoal."""
import json
import subprocess
import sys
import time
import winreg
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def executavel(nome):
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for flag in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\"+nome,
                                    0, winreg.KEY_READ | flag) as chave:
                    valor, _ = winreg.QueryValueEx(chave, None)
                    if Path(valor.strip('"')).is_file():
                        return valor.strip('"')
            except OSError:
                pass
    return None


def main():
    from dataclasses import asdict
    from sistema_toke.gerenciador_janelas import BackendWindows, GerenciadorJanelas
    b = BackendWindows()
    manager = GerenciadorJanelas(backend=b)
    pasta = ROOT / "docs/validacao_janelas"
    pasta.mkdir(exist_ok=True, parents=True)
    resultados, criadas = [], []
    try:
        for nome in ("chrome.exe", "msedge.exe"):
            exe = executavel(nome)
            if not exe:
                resultados.append({"app": nome, "status": "não instalado"})
                continue
            titulo = "AUTOWORK_BROWSER_"+uuid4().hex[:8]
            html = pasta / (titulo+".html")
            html.write_text(f"<!doctype html><title>{titulo}</title><h1>Teste local AUTOWORK</h1><p>Total fictício: 42.</p>", encoding="utf-8")
            perfil = pasta / ("browser-profile-"+nome)
            antes = {j.hwnd for j in b.listar()}
            subprocess.Popen([exe, "--user-data-dir="+str(perfil), "--no-first-run", "--no-default-browser-check",
                "--disable-background-mode", "--force-renderer-accessibility", "--new-window", html.as_uri()],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            fim, janela = time.monotonic()+20, None
            while time.monotonic() < fim:
                candidatas = [j for j in b.listar() if j.hwnd not in antes and titulo in j.titulo]
                if len(candidatas) == 1:
                    janela = candidatas[0]
                    break
                time.sleep(0.2)
            if not janela:
                resultados.append({"app": nome, "status": "janela não encontrada"})
                continue
            criadas.append(janela)
            operacoes = []
            for acao in ("minimizar_janela", "restaurar_janela", "maximizar_janela", "restaurar_janela", "focar_janela"):
                inicio = time.perf_counter()
                r = manager.executar(acao, alvo=asdict(janela))
                operacoes.append({"acao": acao, "confirmado": r["confirmado"], "ms": (time.perf_counter()-inicio)*1000})
            r = manager.executar("ler_interface", alvo=asdict(janela), modo="leitura_literal")
            if not (r["confirmado"] and "42" in r["mensagem"]):
                time.sleep(1)
                r = manager.executar("ler_interface", alvo=asdict(janela), modo="leitura_literal")
            operacoes.append({"acao": "ler_interface", "confirmado": r["confirmado"] and "42" in r["mensagem"],
                              "texto_ficticio_diagnostico": r["mensagem"][:1800] if not (r["confirmado"] and "42" in r["mensagem"]) else None,
                              "metricas": {k: v for k, v in r["detalhes"].items() if k.endswith("_ms")}})
            resultados.append({"app": nome, "operacoes": operacoes})
        if len(criadas) == 2:
            r = manager.executar("organizar_janelas", alvos=[asdict(j) for j in criadas])
            resultados.append({"cenario": "navegadores_lado_a_lado", "confirmado": r["confirmado"]})
        for nome in ("winword.exe", "excel.exe", "powerpnt.exe"):
            resultados.append({"app": nome, "instalado_app_paths": bool(executavel(nome))})
    finally:
        for j in criadas:
            atual = b.consultar(j.hwnd)
            if atual and atual.identidade == j.identidade:
                r = manager.executar("fechar_janela", alvo=asdict(atual))
                resultados.append({"cenario": "fechar_navegador_de_teste", "processo": j.processo, "confirmado": r["confirmado"]})
        (pasta / "navegadores.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resultados, ensure_ascii=False))


if __name__ == "__main__":
    main()
