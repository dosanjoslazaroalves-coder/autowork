"""Contexto operacional curto, não persistente, da sessão atual."""
from __future__ import annotations

from threading import RLock
from copy import deepcopy
from typing import Any, Mapping


class ContextoExecucao:
    """Mantém apenas referências úteis para a próxima ordem do usuário."""

    def __init__(self) -> None:
        self._dados: dict[str, Any] = {
            "app_atual": None,
            "projeto_atual": None,
            "ultima_acao": None,
            "ultima_tarefa": None,
            "ultimo_alvo": None,
            "ultimo_resultado": None,
        }
        self._lock = RLock()

    def atualizar(self, **dados: Any) -> dict[str, Any]:
        with self._lock:
            self._dados.update({k: v for k, v in dados.items() if v is not None})
            return dict(self._dados)

    def registrar_acao(
        self,
        acao: str,
        parametros: Mapping[str, Any] | None = None,
        resultado: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = dict(parametros or {})
        alvo = params.get("nome") or params.get("aplicativo") or params.get("alvo")
        observado = dict(resultado or {})
        if isinstance(observado.get("retorno"), dict):
            observado = observado["retorno"]
        janela = observado.get("detalhes", {}).get("janela_info")
        if janela and observado.get("confirmado"):
            self.registrar_janela(janela, acao)
        dados: dict[str, Any] = {
            "ultima_acao": acao,
            "ultimo_alvo": alvo,
            "ultimo_resultado": {k: observado.get(k) for k in ("status", "confirmado", "executado")},
        }
        if acao in {"abrir_app", "abrir_aplicativo"} and alvo:
            dados["app_atual"] = alvo
        if acao in {"abrir_projeto", "abrir_projeto_autowork"} and alvo:
            dados["projeto_atual"] = alvo
        return self.atualizar(**dados)

    def registrar_janela(self, janela, acao):
        """Somente identidade/estado: nunca guarde textos extraídos no contexto."""
        dados = {k: janela.get(k) for k in ("hwnd", "pid", "criado_em", "processo", "estado")}
        with self._lock:
            if acao == "fechar_janela":
                self._dados["janelas_recentes"] = [r for r in self._dados.get("janelas_recentes", []) if r.get("hwnd") != dados["hwnd"]]
                for chave in ("janela_alvo", "janela_anterior", "janela_aberta", "janela_minimizada"):
                    if (self._dados.get(chave) or {}).get("hwnd") == dados["hwnd"]:
                        self._dados[chave] = None
                return
            anterior = self._dados.get("janela_alvo")
            if anterior and anterior != dados and anterior.get("hwnd") != dados.get("hwnd"):
                self._dados["janela_anterior"] = anterior
            self._dados["janela_alvo"] = dados
            self._dados["ultima_acao"] = acao
            recentes = self._dados.get("janelas_recentes", [])
            self._dados["janelas_recentes"] = ([r for r in recentes if r.get("hwnd") != dados["hwnd"]] + [dados])[-8:]
            if acao == "minimizar_janela":
                self._dados["janela_minimizada"] = dados
            if acao == "abrir_app":
                self._dados["janela_aberta"] = dados

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._dados)

    def resolver_referencia(self, texto: str) -> str:
        """Expande referências simples usando o último alvo conhecido."""
        if not isinstance(texto, str):
            return texto
        contexto = self.snapshot()
        alvo = contexto.get("ultimo_alvo") or contexto.get("app_atual")
        if not alvo:
            return texto
        import re

        if re.search(r"\b(ele|ela|isso|isto|esse app|esse aplicativo)\b", texto, re.I):
            return re.sub(
                r"\b(ele|ela|isso|isto|esse app|esse aplicativo)\b",
                str(alvo),
                texto,
                flags=re.I,
            )
        return texto
