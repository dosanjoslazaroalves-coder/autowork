import json
import logging
import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Any, Mapping

from providers import groq_client
from providers.exceptions import ProviderError

try:
    import requests
except ImportError: 
    requests = None


logger = logging.getLogger(__name__)


_VERBOS_OPERACIONAIS = re.compile(
    r"\b(?:abr[ae]ir?|iniciar?|executar?|rodar?|fechar?|encerrar?|minimizar?|"
    r"mostrar?|abrir|pesquisar|buscar|aumentar|diminuir)\b",
    re.IGNORECASE,
)
_PALAVRAS_NUMERO = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "três": 3,
    "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
    "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13,
    "quatorze": 14, "quinze": 15, "vinte": 20, "trinta": 30,
}
_CONVERSAO_HORARIO = re.compile(
    r"(?:(?:autowork|auto-work|auto\s*work|work)\b[,: ]*)?"
    r"(?:(?:por favor|favor)[, ]+)?"
    r"(?:converta|converter|converte)\s+"
    r"(?P<hora>\d{1,2}(?::\d{2}|h\d{0,2})?)(?:\s+horas?)?\s+"
    r"(?:de|do|da|em|no|na)\s+(?P<origem>.+?)\s+para\s+"
    r"(?:(?:o hor[aá]rio d[aeo]|o|a)\s+)?(?P<destino>.+)",
    re.IGNORECASE,
)
_DATA_CONVERSAO = re.compile(
    r"[, ]+(?:(?:em|no dia|dia)\s+)?"
    r"(?P<data>\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})$",
    re.IGNORECASE,
)


def _sem_acentos(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texto or ""))
        if unicodedata.category(c) != "Mn"
    ).casefold()


def _reconhecer_conversao_horario(texto: str) -> dict[str, Any] | None:
    frase = " ".join(texto.split()).rstrip(" ?!.,")
    conversao = _CONVERSAO_HORARIO.fullmatch(frase)
    if conversao is None:
        return None

    parametros = conversao.groupdict()
    parametros["hora"] = parametros["hora"].lower().rstrip("h").replace("h", ":")
    parametros["origem"] = parametros["origem"].rstrip(", ")
    for local in ("origem", "destino"):
        data = _DATA_CONVERSAO.search(parametros[local])
        if data:
            parametros[local] = parametros[local][:data.start()].strip()
            parametros["data"] = data["data"]
            break
    parametros["texto_original"] = texto
    return _intencao("converter_horario", parametros, tipo="hora")


def _extrair_alvo_catalogado(texto: str) -> tuple[str, str] | None:
    """Localiza o alvo por entidade, sem depender da posição do verbo."""
    from sistema_toke.catalogo.catalogo_app import MAPA_APPS, resolver_nome_app
    from sistema_toke.catalogo.catalogo_site import CATALOGO_SITES

    frase = _sem_acentos(texto)
    candidatos: list[tuple[int, str, str, str]] = []
    for alias in MAPA_APPS:
        alias_norm = _sem_acentos(alias)
        if re.search(rf"(?<!\w){re.escape(alias_norm)}(?!\w)", frase):
            nome = resolver_nome_app(alias)
            if nome:
                candidatos.append((len(alias_norm), "abrir_app", alias, nome))
    for chave, info in CATALOGO_SITES.items():
        aliases = [info.nome, *info.sinonimos, chave]
        for alias in aliases:
            alias_norm = _sem_acentos(alias)
            if re.search(rf"(?<!\w){re.escape(alias_norm)}(?!\w)", frase):
                candidatos.append((len(alias_norm), "abrir_site", alias, info.url))
    if not candidatos:
        return None
    _, acao, alvo, resolvido = max(candidatos, key=lambda item: item[0])
    return acao, resolvido


def _extrair_agendamento(texto: str) -> tuple[str, dict[str, Any] | None]:
    """Retorna o comando sem a expressão temporal e o agendamento efêmero."""
    if not texto:
        return texto, None
    original = texto.strip()
    sem_acentos = _sem_acentos(original)
    unidades = r"segundos?|minutos?|horas?"
    padrao_relativo = re.search(
        rf"\bdaqui\s+a\s+(?P<quant>\d+|[a-zà-ú]+)\s+(?P<unidade>{unidades})\b",
        sem_acentos,
        re.IGNORECASE,
    )
    if padrao_relativo:
        valor_raw = padrao_relativo.group("quant")
        valor = int(valor_raw) if valor_raw.isdigit() else _PALAVRAS_NUMERO.get(valor_raw, 0)
        unidade = padrao_relativo.group("unidade").lower()
        multiplicador = 3600 if unidade.startswith("hora") else 60 if unidade.startswith("minuto") else 1
        if valor > 0:
            base = original[: padrao_relativo.start()].rstrip(" ,.;")
            return base, {
                "tipo": "relativo",
                "atraso_segundos": valor * multiplicador,
                "expressao": padrao_relativo.group(0),
            }

    padrao_absoluto = re.search(
        r"\b(?:às|as)\s+(?P<hora>\d{1,2})(?::(?P<minuto>\d{2}))?\s*(?:horas?)?\b",
        original,
        re.IGNORECASE,
    )
    if padrao_absoluto:
        hora = int(padrao_absoluto.group("hora"))
        minuto = int(padrao_absoluto.group("minuto") or 0)
        if 0 <= hora <= 23 and 0 <= minuto <= 59:
            agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
            alvo = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
            if alvo <= agora:
                from datetime import timedelta
                alvo += timedelta(days=1)
            return original[: padrao_absoluto.start()].rstrip(" ,.;"), {
                "tipo": "absoluto",
                "atraso_segundos": max(0.0, (alvo - agora).total_seconds()),
                "expressao": padrao_absoluto.group(0),
                "hora": f"{hora:02d}:{minuto:02d}",
            }
    return original, None


def _comando_natural(texto: str) -> dict[str, Any] | None:
    """Resolve localmente pedidos naturais cujo alvo já está no catálogo."""
    if not _VERBOS_OPERACIONAIS.search(texto):
        return None
    alvo = _extrair_alvo_catalogado(texto)
    if not alvo:
        return None
    acao, valor = alvo
    texto_sem_acentos = _sem_acentos(texto)
    if re.search(r"\b(?:fechar|fecha|feche|encerrar|encerra|encerre)\b", texto_sem_acentos):
        return {
            "tipo": "comando",
            "acao": "fechar_janela",
            "intencao": "FECHAR_JANELA",
            "parametros": {},
            "entidades": {"alvo": valor},
            "confianca": 0.9,
            "precisa_confirmacao": False,
            "fala": "",
            "falar": False,
        }
    if not re.search(r"\b(?:abrir|abra|abre|iniciar|inicie|inicia|executar|execute|rodar|rode)\b", texto_sem_acentos):
        return None
    # Para sites, o catálogo já fornece a URL segura; para apps, o nome é
    # canônico. Nenhuma string da frase vira código executável.
    parametros = {"nome": valor} if acao == "abrir_app" else {"url": valor}
    return {
        "tipo": "comando",
        "acao": acao,
        "intencao": acao.upper(),
        "parametros": parametros,
        "entidades": {"aplicativo" if acao == "abrir_app" else "site": valor},
        "confianca": 0.97,
        "precisa_confirmacao": False,
        "fala": "",
        "falar": False,
    }


class InterpretadorComplexo:

    def __init__(self, modelo, url):
        modelo = "openai/gpt-oss-120b"
        url = groq_client.BASE_URL

        self.modelo = modelo
        self.url = url

    def interpretar(self, texto):
        # Usa o mesmo contrato validado do pipeline operacional.
        from sistema_toke.resolvedor_ia import interpretar_com_ia
        return interpretar_com_ia(texto)


def interpretar(texto: Any, contexto: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    from filtro import filtrar, ResultadoFiltro

    if isinstance(texto, ResultadoFiltro):
        info_filtro = texto
    elif isinstance(texto, str):
        info_filtro = filtrar(texto)
    else:
        return _intencao("desconhecido", {}, tipo="desconhecido", confianca=0.0)

    texto_original = info_filtro.texto_original
    texto_filtrado = info_filtro.texto_filtrado
    if not texto_filtrado or not texto_filtrado.strip():
        return _intencao("desconhecido", {"texto_original": texto_original}, tipo="desconhecido", confianca=0.0)

    # Entrada ambígua / desconexa de STT detectada pelo filtro:
    if info_filtro.ambiguo and info_filtro.confianca <= 0.35:
        return {
            "tipo": "desconhecido",
            "acao": None,
            "intencao": None,
            "parametros": {"texto_original": texto_original},
            "confianca": info_filtro.confianca,
            "fala": "",
            "falar": True,
            "mensagem": "Qual aplicativo ou ação você deseja? Especifique o nome para eu continuar.",
            "texto_original": texto_original,
            "texto_filtrado": texto_filtrado,
        }

    # Segurança: preserva o sentido da fala original antes de qualquer parser.
    original_seguro = _sem_acentos(texto_original)
    pergunta_como = re.search(r"\b(?:como (?:eu )?(?:faco|abro|abrir|fecho|fechar|posso|funciona|minimizar|maximizar)|expli[qc]\w*|ensin\w*|significa)\b", original_seguro)
    hipotetico = re.search(r"\b(?:estava pensando|pensei em|se eu|caso eu|suponha)\b", original_seguro)
    negacao = re.search(r"\b(?:nao|nunca|jamais|cancele|cancela|esquece|esqueca)\b", original_seguro)
    explica_mensagem = re.search(r"\bexpli[qc]\w*\b.*\b(?:mensagem|erro|aviso)\b", original_seguro)
    pergunta_clima = re.match(r"^como (?:vai estar|esta|estara|ficara)\b.*\b(?:clima|tempo|temperatura)\b", original_seguro)
    if ((pergunta_como or (re.match(r"^como\b", original_seguro) and not pergunta_clima)) and not explica_mensagem) or hipotetico:
        if re.search(r"\bexplique o (?:projeto|autowork)\b", original_seguro):
            return _intencao("apresentar", {"texto_original": texto_original}, tipo="apresentacao")
        return _intencao("chat", {"texto_original": texto_original}, tipo="conversa")
    if re.match(r"^(?:o que (?:e|significa)|fale sobre|me conte sobre)\b", original_seguro) and not re.search(r"\b(?:autowork|projeto)\b", original_seguro):
        return _intencao("chat", {"texto_original": texto_original}, tipo="conversa")

    # A gramática opera antes da normalização destrutiva e da substituição
    # textual de pronomes. Referências ficam simbólicas até consultar o HWND.
    from sistema_toke.intencoes_interface import reconhecer_interface
    texto_interface, agenda_interface = _extrair_agendamento(texto_original)
    info_interface = filtrar(texto_interface)
    interface = reconhecer_interface(info_interface.texto_filtrado)
    if interface is not None:
        if agenda_interface:
            interface["agendamento"] = agenda_interface
        interface["texto_original"] = texto_original
        interface["texto_filtrado"] = texto_filtrado
        return interface
    if negacao:
        return {"tipo": "desconhecido", "acao": None, "parametros": {"texto_original": texto_original},
                "confianca": 0.0, "falar": True,
                "mensagem": "Não executei a solicitação. Pode esclarecer o que deseja fazer?"}

    conversao = _reconhecer_conversao_horario(texto_original)
    if conversao is not None:
        return conversao

    if contexto:
        from core.contexto_execucao import ContextoExecucao
        contexto_sessao = ContextoExecucao()
        contexto_sessao.atualizar(**dict(contexto))
        texto_filtrado = contexto_sessao.resolver_referencia(texto_filtrado)

    texto_comando, agendamento = _extrair_agendamento(texto_filtrado)
    frase = re.sub(r"[?!.,;:]+", "", " ".join(texto_comando.lower().split()))

    # Pedido natural com entidade conhecida: mantém o caminho rápido e não
    # exige que o verbo seja a primeira palavra da frase.
    pergunta_explicativa = bool(
        re.search(
            r"^(?:voc[eê]|vc)\s+(?:sabe|consegue|pode)\b|"
            r"^como\s+(?:eu\s+)?(?:abro|fa[cç]o)\b|"
            r"\b(?:explicar|ensinar|significa|defini[cç][aã]o)\b",
            texto_comando,
            re.IGNORECASE,
        )
    )
    from sist_comd_complex import detectar_comando_complexo
    natural = None if pergunta_explicativa or detectar_comando_complexo(texto_comando) else _comando_natural(texto_comando)
    if natural is not None:
        if agendamento:
            natural["agendamento"] = agendamento
            natural["tipo"] = "comando"
        natural["texto_original"] = texto_original
        natural["texto_filtrado"] = texto_filtrado
        natural["texto_comando"] = texto_comando
        return natural

    if not info_filtro.eh_pergunta:
        try:
            from sist_comd_complex import detectar_comando_complexo, interpretar_comando_complexo

            # O filtro remove pontuação para os comandos simples, mas vírgulas
            # são delimitadores semânticos em listas de ações complexas. Use a
            # fala original quando ela contém esse marcador; o parser complexo
            # já remove wake word e normaliza o restante.
            texto_original_sem_wake = re.sub(
                r"^(?:autowork|auto-work|auto\s*work|work)\b[,\s:]*",
                "",
                texto_original,
                flags=re.IGNORECASE,
            ).strip()
            texto_complexo = (
                texto_original
                if "," in texto_original
                and re.match(
                    r"^(?:abra|abre|abrir|inicie|iniciar|execute|executar|rode|rodar|"
                    r"feche|fechar|fecha|minimize|minimizar|minimiza|mostre|mostrar)\b",
                    texto_original_sem_wake,
                    flags=re.IGNORECASE,
                )
                else texto_filtrado
            )
            if detectar_comando_complexo(texto_complexo):
                plano = interpretar_comando_complexo(texto_complexo)
                plano["texto_original"] = texto_original
                plano["texto_filtrado"] = texto_filtrado
                plano["texto_comando"] = texto_comando
                plano["intencao"] = "COMANDO_COMPLEXO"
                if agendamento:
                    plano["agendamento"] = agendamento
                return plano
        except Exception as exc:
            import logging

            logging.getLogger(__name__).debug(
                "Falha ao detectar comando complexo: %s", exc
            )

    # Comando só vale quando a FRASE ORIGINAL/FILTRADA começa com verbo do catálogo
    # (ou é um comando fixo). Não usar o texto normalizado aqui: ele remove
    # "você/sabe/como" e transformaria perguntas em comandos.
    from sistema_toke.catalogo.catalogo_verbo import MAPA_VERBOS, PALAVRAS_DESCARTE
    from sistema_toke.normalizador import normalizar
    from sistema_toke.parser import parse
    from sistema_toke.resolvedor import resolver

    frase_comando = re.sub(r"^(por favor|favor)\s+", "", frase).strip()
    tokens_comando = frase_comando.split()
    while tokens_comando and tokens_comando[0] in PALAVRAS_DESCARTE:
        tokens_comando = tokens_comando[1:]
    comeca_com_verbo = bool(tokens_comando) and (
        tokens_comando[0] in MAPA_VERBOS
        or (len(tokens_comando) >= 2 and f"{tokens_comando[0]} {tokens_comando[1]}" in MAPA_VERBOS)
    )

    eh_clima = re.search(r"\b(clima|tempo|temperatura|chover|previsão|previsao)\b", frase)

    # 1. Tentativa deterministica. Perguntas que contem um pedido operacional
    # conhecido ("pode abrir o Codex?") tambem passam pelo parser; perguntas
    # sobre como executar algo continuam sendo conversa.
    comando = parse(texto_comando)
    resolvido_previo = resolver(comando) if comando else None
    pedido_operacional = _eh_pedido_operacional(
        frase,
        info_filtro.eh_pergunta,
        comando,
        resolvido_previo,
    )
    pedido_natural = bool(_VERBOS_OPERACIONAIS.search(frase)) and not bool(
        re.search(r"\b(?:sabe|explicar|ensinar|significa|definição|definicao)\b", frase)
    )
    if comando and not eh_clima and (comeca_com_verbo or comando.get("pronto") or pedido_operacional or pedido_natural):
            # Hora/data são tratadas pelo módulo de tempo, não pelo executor.
            if comando.get("acao") == "informar_hora":
                return _intencao("consultar_horario", {"local": _extrair_local(frase), "texto_original": texto_original}, tipo="hora")
            if comando.get("acao") == "informar_data":
                return _intencao("consultar_data", {"expressao": "hoje", "local": _extrair_local(frase), "texto_original": texto_original}, tipo="hora")

            resolvido = resolvido_previo
            if resolvido:
                params = dict(resolvido.get("parametros", {}))
                resultado = {
                    "tipo": "comando",
                    "acao": resolvido["acao"],
                    "intencao": resolvido["acao"].upper(),
                    "parametros": params,
                    "confianca": 0.99,
                    "fala": "",
                    "falar": False,
                    "texto_original": texto_original,
                    "texto_filtrado": texto_filtrado,
                    "texto_comando": texto_comando,
                }
                if agendamento:
                    resultado["agendamento"] = agendamento
                return resultado

            # Parser determinístico não conseguiu resolver o alvo diretamente.
            # Consulta a IA Local antes de declarar o comando como não resolvido.
            try:
                from sistema_toke.resolvedor_ia import interpretar_com_ia
                intencao_ia = interpretar_com_ia(texto_filtrado)
                if intencao_ia is not None:
                    intencao_ia["texto_original"] = texto_original
                    intencao_ia["texto_filtrado"] = texto_filtrado
                    intencao_ia["intencao"] = intencao_ia.get("acao", "").upper()
                    if agendamento:
                        intencao_ia["agendamento"] = agendamento
                    return intencao_ia
            except Exception as exc:
                import logging
                logging.getLogger(__name__).debug("Falha no fallback do resolvedor IA: %s", exc)

            # Parser reconheceu a ação, mas o alvo não existe (app/site desconhecido).
            resultado = {
                "tipo": "comando",
                "acao": comando.get("acao", ""),
                "intencao": comando.get("acao", "").upper(),
                "parametros": {"alvo": comando.get("alvo"), "texto_original": texto_original},
                "confianca": 0.6,
                "fala": "",
                "falar": False,
                "resolvido": False,
                "texto_original": texto_original,
                "texto_filtrado": texto_filtrado,
            }
            if agendamento:
                resultado["agendamento"] = agendamento
            resultado["texto_comando"] = texto_comando
            return resultado

    # 2. Clima
    if re.search(r"\b(clima|tempo|temperatura|chover|previsão|previsao)\b", frase):
        data_match = re.search(r"\b(hoje|amanhã|amanha|ontem|daqui a \d+ dias?|daqui a uma semana|próxima \w+(?:-feira)?|proxima \w+(?:-feira)?)\b", frase)
        data = data_match.group(1) if data_match else "hoje"

        frase_sem_data = re.sub(r"\b(hoje|amanhã|amanha|ontem|daqui a \d+ dias?|daqui a uma semana|próxima \w+(?:-feira)?|proxima \w+(?:-feira)?)\b", "", frase).strip()
        local_match = re.search(r"\b(?:em|no|na|para|de)\s+(.+)$", frase_sem_data)
        local = local_match.group(1).strip() if local_match else "São Paulo"

        return _intencao("consultar_clima", {"local": local, "data": data, "texto_original": texto_original}, tipo="clima")

    # 3. Hora / Data (módulo de tempo)
    # Diferença de Horário
    if re.search(r"\b(diferença|diferenca)\b.*\bhorário\b", frase):
        partes = re.search(r"entre\s+(.+?)\s+e\s+(.+)$", frase)
        return _intencao("diferenca_horario", {
            "origem": partes.group(1).strip() if partes else "Brasil",
            "destino": partes.group(2).strip() if partes else "Japão",
            "texto_original": texto_original,
        }, tipo="hora")

    # Consultar Data
    if re.search(r"\b(data|dia)\b", frase):
        expressao_match = re.search(r"\b(hoje|amanhã|amanha|ontem|daqui a \d+ dias?|daqui a uma semana|próxima \w+(?:-feira)?|proxima \w+(?:-feira)?)\b", frase)
        expressao = expressao_match.group(1) if expressao_match else "hoje"

        local_match = re.search(r"\b(?:em|no|na)\s+(.+)$", re.sub(r"\b(hoje|amanhã|amanha|ontem)\b", "", frase))
        local = local_match.group(1).strip() if local_match else "Brasil"

        return _intencao("consultar_data", {"expressao": expressao, "local": local, "texto_original": texto_original}, tipo="hora")

    # Consultar Horário
    if re.search(r"\b(hora|horas|horário|horario)\b", frase):
        return _intencao("consultar_horario", {"local": _extrair_local(frase), "texto_original": texto_original}, tipo="hora")

    # Localização do usuário ("onde estou?") — o módulo não recebe parâmetros.
    if re.search(
        r"\b(onde (eu )?estou|minha localiza(ç|c)(ã|a)o"
        r"|em que (cidade|pa(í|i)s|lugar|estado) (eu )?estou)\b",
        frase,
    ):
        return _intencao("consultar_localizacao", {"texto_original": texto_original}, tipo="informacao")

    # 4. Apresentação do AUTOWORK — apenas pedidos explícitos de apresentação.
    #    Perguntas de identidade/capacidade ("quem é você?", "o que você
    #    pode fazer?") ficam para o chatbot, que conhece o AUTOWORK.
    if re.search(
        r"\b(apresente (?:o projeto )?autowork|apresente o projeto|se apresente?|se apresenta|se apresentar"
        r"|o que (é|e) o (autowork|projeto)"
        r"|(me )?explique o (projeto|autowork)"
        r"|fale sobre o autowork)\b",
        frase,
    ):
        return _intencao("apresentar", {"texto_original": texto_original}, tipo="apresentacao")

    # 5. Fallback com GroqCloud para comandos em linguagem natural
    #    Acionado somente quando o sistema determinístico não identificou o comando.
    #    Perguntas de conversa ("você sabe...", "o que significa...", "quem é...", etc.)
    #    seguem diretamente para a conversa.
    eh_pergunta_conversa = info_filtro.eh_pergunta or bool(
        re.search(
            r"\b(voc[eê]|vc)\s+(sabe|consegue|pode)\b"
            r"|^(como|o que significa|por que|porque|qual|quem|quando|quanto)\b"
            r"|\b(piada|sentido da vida|me conte|conte|explique|o que [ée])\b",
            frase,
        )
    )

    if not eh_pergunta_conversa:
        try:
            from providers.ollama_local import resolver_intencao
            local = resolver_intencao(info_interface.texto_filtrado)
            if local is not None:
                local["texto_original"] = texto_original
                local["texto_filtrado"] = texto_filtrado
                return local
            from sistema_toke.resolvedor_ia import interpretar_com_ia
            intencao_ia = interpretar_com_ia(texto_filtrado)
            if intencao_ia is not None:
                intencao_ia["texto_original"] = texto_original
                intencao_ia["texto_filtrado"] = texto_filtrado
                intencao_ia["intencao"] = intencao_ia.get("acao", "").upper()
                return intencao_ia
        except Exception as exc:
            import logging
            logging.getLogger(__name__).debug("Falha no fallback do resolvedor IA: %s", exc)

    # 6. Conversa (fallback para o chatbot)
    return {
        "tipo": "conversa",
        "acao": "chat",
        "intencao": None,
        "parametros": {"texto_original": texto_original, "texto_filtrado": texto_filtrado},
        "confianca": 0.5,
        "fala": "",
        "falar": True,
        "texto_original": texto_original,
        "texto_filtrado": texto_filtrado,
    }


def _eh_pedido_operacional(
    frase: str,
    eh_pergunta: bool,
    comando: dict[str, Any] | None,
    resolvido: dict[str, Any] | None,
) -> bool:
    """Distingue pedido operacional em forma de pergunta de conversa."""
    if not comando or not resolvido:
        return False
    if not eh_pergunta:
        return True

    # "voce sabe como abrir..." e "como eu abro..." pedem explicacao.
    if re.search(
        r"^(?:voc[eê]|vc)\s+sabe\b"
        r"|^(?:voc[eê]|vc)\s+(?:consegue|pode)\s+(?:me\s+)?(?:explicar|dizer|ensinar|falar|contar)\b"
        r"|^como\s+(?:eu\s+)?(?:abro|fa[cç]o|posso)\b"
        r"|^(?:o que|qual|quem|por que|porque|quando|onde|quanto)\b",
        frase,
    ):
        return False

    # Formas interrogativas de cortesia sao comandos quando o alvo foi
    # resolvido pelo catalogo: "pode abrir o Codex?".
    return bool(re.search(
        r"^(?:pode|poderia|consegue|ser[aá]\s+que\s+pode|ser[aá]\s+que\s+consegue)\b",
        frase,
    )) or bool(re.search(r"\b(?:abra|abre|abrir|inicie|iniciar|execute|rod[ae]|pesquise|pesquisar)\b", frase))


def _extrair_local(frase: str) -> str:
    local_match = re.search(r"\b(?:em|no|na|nos|nas|de|do|da|dos|das)\s+(.+)$", frase)
    return local_match.group(1).strip() if local_match else "Brasil"


def _intencao(
    acao: str,
    parametros: dict[str, Any],
    tipo: str = "informacao",
    confianca: float = 0.95,
    falar: bool = True,
) -> dict[str, Any]:
    return {"tipo": tipo, "acao": acao, "parametros": parametros,
            "confianca": confianca, "fala": "", "falar": falar}
