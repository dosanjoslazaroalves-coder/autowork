"""Detecção de palavra-chave (wake word) 'AUTOWORK'."""
from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

WAKE_WORD = "work"
# Variantes comuns de transcrição incorreta pelo Google STT
_VARIANTES = frozenset({ "work", "auto-work", "auto"})


def detectar(texto: Optional[str], palavra: Optional[str] = None) -> Tuple[bool, str]:
    """Verifica se wake word está presente no texto.

    Returns:
        (detectado, comando_limpo): bool indicando detecção e
        texto com a wake word removida.
    """
    if texto is None:
        return False, ""

    texto_lower = texto.lower().strip()

    variantes = {palavra.casefold().strip()} if palavra else {*_VARIANTES, "autowork", "auto work"}
    padrao = r"(?<!\w)(?:" + "|".join(re.escape(v) for v in sorted(variantes, key=len, reverse=True)) + r")(?!\w)"
    if re.search(padrao, texto_lower):
        comando = re.sub(padrao, "", texto_lower)
        comando = re.sub(r"\s+", " ", comando).strip(" ,.")
        logger.info("Wake word detectada. Comando extraído: %r", comando)
        return True, comando

    return False, ""
