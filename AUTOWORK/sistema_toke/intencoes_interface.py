"""Gramática de operações de interface. Conserva negações e nomes compostos."""
from __future__ import annotations

import re
import unicodedata


def texto_chave(texto):
    return " ".join("".join(c for c in unicodedata.normalize("NFD", str(texto))
                            if unicodedata.category(c) != "Mn").casefold().split())


ACOES_JANELA = frozenset({
    "fechar_janela", "minimizar_janela", "maximizar_janela", "restaurar_janela",
    "focar_janela", "posicionar_janela", "mover_janela", "redimensionar_janela",
    "organizar_janelas", "transferir_janela", "consultar_janelas", "consultar_monitores",
    "consultar_estado_janela", "ler_interface", "mapear_interface", "interagir_interface",
})

_VERBOS = [
    ("fechar_janela", r"\b(?:fecha[re]?|feche|encerra[re]?|encerre)\b"),
    ("minimizar_janela", r"\b(?:minimiza[re]?|minimize|esconde[ra]?|esconda|segundo plano|barra de tarefas|tira .+ da minha frente)\b"),
    ("restaurar_janela", r"\b(?:restaura[re]?|restaure|recupera[re]?|recupere|volta com|mostra novamente|tamanho normal|desfaz a maximizacao)\b"),
    ("maximizar_janela", r"\b(?:maximiza[re]?|maximize)\b"),
    ("focar_janela", r"\b(?:foca[re]?|foque|traz|traga|primeiro plano|mostra[re]?|mostre|volta para|muda para|continuar usando|alterna[re]?)\b"),
]


def _comando(acao, **parametros):
    return {"tipo": "comando", "acao": acao, "intencao": acao.upper(),
            "parametros": parametros, "confianca": 0.99, "falar": acao in {
                "ler_interface", "mapear_interface", "consultar_janelas",
                "consultar_monitores", "consultar_estado_janela"}}


def _esclarecer(mensagem):
    return {"tipo": "desconhecido", "acao": None, "parametros": {},
            "mensagem": mensagem, "falar": True, "confianca": 0.0}


def extrair_alvos(frase):
    """Entidades por maior alias, mantendo navegador genérico ambíguo."""
    from sistema_toke.catalogo.catalogo_app import MAPA_APPS

    candidatos = []
    for alias, nome in MAPA_APPS.items():
        alias = texto_chave(alias)
        if alias in {"controle", "code", "notas", "player", "arquivos", "pasta", "pastas", "navegador", "browser", "nav"}:
            continue  # substantivos comuns não identificam um aplicativo com segurança
        for m in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", frase):
            candidatos.append((m.start(), m.end(), nome))
    for m in re.finditer(r"\b(?:navegador|browser)\b", frase):
        candidatos.append((m.start(), m.end(), "navegador"))
    escolhidos = []
    for inicio, fim, nome in sorted(candidatos, key=lambda x: -(x[1] - x[0])):
        if not any(inicio < f and fim > i for i, f, _ in escolhidos):
            escolhidos.append((inicio, fim, nome))
    return list(dict.fromkeys(n for _, _, n in sorted(escolhidos)))


def reconhecer_interface(texto):
    frase = texto_chave(texto)
    frase = re.sub(r"^(?:autowork|auto-work|auto work|work)\b[,\s:]*", "", frase)
    condicional = re.search(r"\b(?:se|caso)\s+(?:ainda\s+)?nao\s+(?:estiver|esteja|estiverem)\s+abert[oa]s?\b", frase)
    if condicional:
        sem_condicao = frase[:condicional.start()] + frase[condicional.end():]
        alvos_condicao = extrair_alvos(sem_condicao)
        if len(alvos_condicao) == 1 and re.search(r"\b(?:abra|abre|abrir|mostra|mostre|traz|traga|foca|foque)\b", sem_condicao) and not re.search(r"\b(?:nao|nunca|jamais|sem)\b", sem_condicao):
            return _comando("focar_janela", alvo=alvos_condicao[0], abrir_se_ausente=True)
    if re.search(r"\b(?:como (?:eu )?(?:faco|fecho|abro|posso|minimizo|maximizo|restauro)|ensine|ensina|estava pensando|suponha|se eu)\b", frase):
        return None
    # Não reinterprete agendamentos nem sequências heterogêneas como uma ação única.
    if re.search(r"\b(?:daqui a|as \d|depois|em seguida)\b", frase):
        return None
    if re.search(r"\be\s+(?:abra|abre|abrir|fecha|feche|minimiza|maximiza|restaura|clique)\b", frase):
        return None

    # Exceção linguística: "não preciso mais do Chrome, fecha ele" não nega fechar.
    frase = re.sub(r"\bnao preciso mais\b", "dispenso", frase)
    clausulas = re.split(r"\s*(?:[,;]|\bmas\b|\bporem\b|\bexceto\b)\s*", frase)
    positivas = [c for c in clausulas if not re.search(r"\b(?:nao|nunca|jamais|sem|mantenha)\b|\b(?:deixa|deixe)\b.*\babert[oa]\b", c)]
    if len(positivas) != len(clausulas):
        # Uma conjunção dentro da mesma cláusula pode ter escopo incerto.
        negativas = [c for c in clausulas if c not in positivas]
        if any(re.search(r"\b(?:e|ou)\b", c) for c in negativas):
            return _esclarecer("Não executei: a restrição tem escopo ambíguo. Especifique os alvos separadamente.")
        positiva = " ".join(positivas)
        excluidos = {a for c in negativas for a in extrair_alvos(c)}
        if not positiva.strip():
            return _esclarecer("Nenhuma operação executada: solicitação negativa.")
    else:
        positiva, excluidos = frase, set()
    alvos = [a for a in extrair_alvos(positiva) if a not in excluidos]
    if len(positivas) != len(clausulas):
        if (not alvos or "navegador" in alvos or "navegador" in excluidos or
            any(not extrair_alvos(c) or re.search(r'[\"\']', c) for c in negativas)):
            return _esclarecer("A restrição pode incluir o alvo contextual ou genérico. Informe explicitamente qual aplicativo deve receber a operação.")
    if len(alvos) > 1 and re.search(r"\bou\b", positiva):
        return _esclarecer("Qual dos aplicativos deve receber a operação?")
    if len(alvos) == 1 and re.search(r"\be\s+(?!(?:primeiro|segundo|ultimo)\b)", positiva):
        return _esclarecer("Há outro alvo ou ação na frase que não consegui identificar. Especifique os aplicativos.")
    titulo_explicito = re.search(r'\bjanela\s+[\"\'](.+?)[\"\']', positiva)
    if titulo_explicito:
        alvos = [titulo_explicito.group(1)]
    referencia = "janela_ativa"
    if re.search(r"\b(?:anterior|estava usando antes)\b", positiva):
        referencia = "janela_anterior"
    elif re.search(r"\b(?:ultimo aplicativo|ultima janela).*(?:abriu|aberto)\b", positiva):
        referencia = "ultimo_aberto"
    elif re.search(r"\b(?:que .*minimizou|que minimizou|minimizada)\b", positiva):
        referencia = "ultima_minimizada"
    elif re.search(r"\b(?:o outro|os dois|dois aplicativos|entre os dois)\b", positiva):
        referencia = "outro" if "outro" in positiva else "ultimos_dois"
    elif re.search(r"\b(?:ele|ela|isso|isto|aquele programa|esse aplicativo|esse app)\b", positiva):
        referencia = "ultimo_alvo"
    alvo = alvos[0] if len(alvos) == 1 else referencia

    if re.search(r"\b(?:monitores|resolucao|area util)\b", positiva) and not re.search(r"\b(?:move|coloca|joga|transfere)\b", positiva):
        return _comando("consultar_monitores")
    if re.search(r"\b(?:janelas abertas|aplicativos abertos|programas abertos|segundo plano)\b", positiva) and re.search(r"\b(?:quais|liste|lista|identifique|identifica)\b", positiva):
        return _comando("consultar_janelas")
    if re.search(r"\b(?:esta aberto|esta aberta|estado da janela|janela ativa|aplicativo ativo)\b", positiva) and not re.search(r"\b(?:fecha|minimiza|leia|ler|maximiza|restaura)\b", positiva):
        return _comando("consultar_estado_janela", alvo=alvo)

    leitura = re.search(r"\b(?:leia|ler|le|resuma|resumir|explique|explica|o que esta (?:escrito|aparecendo)|qual erro|quais opcoes)\b", positiva)
    if leitura and re.search(r"\b(?:janela|tela|mensagem|aviso|erro|conteudo|aplicativo|selecionado|calculadora|opcoes)\b", positiva):
        modo = "resumo" if re.search(r"\b(?:resuma|resumir)\b", positiva) else "explicacao" if re.search(r"\b(?:explique|explica)\b", positiva) else "leitura_literal"
        return _comando("ler_interface", alvo=alvo, modo=modo,
                        resultado_calculadora="resultado da calculadora" in positiva,
                        selecionado="selecionado" in positiva, opcoes="opcoes" in positiva)
    if re.search(r"\b(?:mapeie|mapear|explore|explorar|controles disponiveis|campos de preenchimento)\b", positiva):
        return _comando("mapear_interface", alvo=alvo)
    controle = re.search(r"\b(?:clique|clica|clicar|selecione|seleciona|expanda|expande|propriedades)\b.*?\b(botao|campo|aba|menu|item|caixa de selecao)\s+(?:chamad[oa]\s+)?[\"']?(.+?)[\"']?$", positiva)
    if controle:
        nome = re.split(r"\s+(?:na janela|no aplicativo|do aplicativo)\s+", controle.group(2))[0].strip(" .?!\"'")
        operacao = "propriedades" if "propriedades" in positiva else "expandir" if re.search(r"\bexpan", positiva) else "selecionar" if re.search(r"\bselecion", positiva) else "clicar"
        return _comando("interagir_interface", alvo=alvo, nome=nome, operacao=operacao,
                        tipo={"botao": "Button", "campo": "Edit", "aba": "TabItem", "menu": "MenuItem", "item": "ListItem", "caixa de selecao": "CheckBox"}[controle.group(1)])

    posicionamento = re.search(r"\b(?:coloca|coloque|move|mova|mover|joga|jogue|centraliza|centralize|divide|divida|organiza|organize|deixa|deixe|redimensiona|redimensione|transfere|transfira)\b", positiva)
    if posicionamento:
        if "lado a lado" in positiva or re.search(r"\b(?:divide|divida|organiza|organize)\b", positiva):
            return _comando("organizar_janelas", alvos=alvos or ["ultimos_dois"])
        monitor = re.search(r"\b(?:monitor\s+(\d+)|(primeiro|segundo|terceiro|proximo) monitor)\b", positiva)
        if monitor:
            indice = int(monitor.group(1)) if monitor.group(1) else {"primeiro": 1, "segundo": 2, "terceiro": 3, "proximo": 0}[monitor.group(2)]
            return _comando("transferir_janela", alvo=alvo, monitor=indice)
        pos = next((p for p in ("esquerda", "direita", "superior", "inferior", "centro") if p in positiva), None)
        if "direito" in positiva:
            pos = "direita"
        elif "esquerdo" in positiva:
            pos = "esquerda"
        if "centraliz" in positiva:
            pos = "centro"
        if pos:
            return _comando("posicionar_janela", alvo=alvo, posicao=pos)
        xy = re.search(r"\b(?:para|em)\s+(-?\d+)\s*[, x]\s*(-?\d+)\b", positiva)
        if xy:
            return _comando("mover_janela", alvo=alvo, x=int(xy.group(1)), y=int(xy.group(2)))
        tamanho = re.search(r"\b(\d{2,5})\s*(?:x|por)\s*(\d{2,5})\b", positiva)
        if tamanho:
            return _comando("redimensionar_janela", alvo=alvo, largura=int(tamanho.group(1)), altura=int(tamanho.group(2)))
        if re.search(r"\b(?:maior|menor)\b", positiva):
            return _comando("redimensionar_janela", alvo=alvo, fator=1.2 if "maior" in positiva else 0.8)
    for acao, padrao in _VERBOS:
        if re.search(padrao, positiva):
            # Atalhos de abas e desktop continuam com seu catálogo existente.
            if re.search(r"\b(?:aba|abas|tudo|(?:as |todas )?(?:janelas|telas)|area de trabalho|desktop|nova janela|janela anonima|codigo|pagina)\b", positiva):
                return None
            if len(alvos) > 1:
                if acao == "fechar_janela":
                    return _comando(acao, alvos=alvos)
                return _esclarecer("Especifique uma janela por operação ou peça para organizar os aplicativos.")
            if not alvos and referencia == "janela_ativa":
                restante = re.sub(padrao, "", positiva)
                restante = re.sub(r"\b(?:voce|pode|poderia|consegue|quero|que|so|o|a|essa|esta|aquela|janela|tela|por|favor|agora|para|frente|minha|do|da|com|normal|tamanho|novamente|desfaz|maximizacao|volta|diminui)\b", " ", restante)
                restante = " ".join(restante.strip(" .?!").split())
                if restante:
                    # Um nome desconhecido jamais vira a janela ativa implicitamente.
                    titulo = re.search(r'[\"\'](.+?)[\"\']', positiva)
                    if titulo:
                        alvo = titulo.group(1)
                    else:
                        return _esclarecer("Informe o aplicativo ou coloque o título específico da janela entre aspas.")
            return _comando(acao, alvo=alvo)
    return None
