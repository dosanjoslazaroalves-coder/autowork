"""Serviço de transcrição de áudio para texto (STT)."""
from __future__ import annotations

import logging
import subprocess
import sys
import time
import re
import audioop
from typing import Optional

import speech_recognition as sr
from audio.config_captura import SEGMENTO_TRANSCRICAO, SOBREPOSICAO_TRANSCRICAO

logger = logging.getLogger(__name__)


class _TrechoAudio(sr.AudioData):
    def get_flac_data(self, convert_rate=None, convert_width=None):
        if sys.platform != "win32":
            return super().get_flac_data(convert_rate, convert_width)

        # O núcleo empacotado pode não ter um stderr herdável depois de
        # inicializar o PortAudio. Dê ao conversor seus próprios canais.
        if convert_width is None and self.sample_width > 3:
            convert_width = 3
        resultado = subprocess.run(
            [sr.get_flac_converter(), "--stdout", "--totally-silent", "--best", "-"],
            input=self.get_wav_data(convert_rate, convert_width),
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=True,
        )
        return resultado.stdout


class ServicoReconhecimento:
    """Transcreve AudioData para texto usando Google Speech API."""

    def __init__(self, recognizer: sr.Recognizer, idioma: str = "pt-BR", cancel_event=None) -> None:
        self.recognizer = recognizer
        self.idioma = idioma
        self.ultimo_erro: Optional[str] = None
        self.ultima_metrica = {}
        self.cancel_event = cancel_event

    def _segmentos(self, audio):
        """PCM em ordem: prefira silêncio no corte; sobreponha só cortes em fala.

        Não grava arquivos. Cada request contém até 25 s, a 16 kHz mono.
        A janela de busca de silêncio usa blocos de 20 ms nos últimos 2 s.
        """
        dados = audio.get_raw_data(convert_rate=16000, convert_width=2)
        taxa = 32000
        limite = SEGMENTO_TRANSCRICAO * taxa
        inicio = 0
        sobreposto = False
        while inicio < len(dados):
            fim = min(inicio + limite, len(dados))
            corte_em_silencio = False
            if fim < len(dados):
                candidatos = range(max(inicio + taxa, fim - 2 * taxa), fim, 640)
                silencios = [i for i in candidatos if audioop.rms(dados[i:i + 640], 2) < 100]
                if silencios:
                    fim = silencios[-1] + 640
                    corte_em_silencio = True
            yield _TrechoAudio(dados[inicio:fim], 16000, 2), sobreposto
            if fim >= len(dados):
                break
            sobreposto = not corte_em_silencio
            inicio = fim - int(SOBREPOSICAO_TRANSCRICAO * taxa) if sobreposto else fim

    @staticmethod
    def _juntar(anterior, atual, sobreposto):
        if not anterior:
            return atual
        palavras = atual.split()
        if sobreposto:
            normalizar = lambda p: re.sub(r"[^\w]", "", p.casefold())
            anteriores = anterior.split()
            for n in range(min(12, len(anteriores), len(palavras)), 0, -1):
                if list(map(normalizar, anteriores[-n:])) == list(map(normalizar, palavras[:n])):
                    palavras = palavras[n:]
                    break
        return " ".join([anterior, *palavras]).strip()

    def transcrever(self, audio: Optional[sr.AudioData]) -> Optional[str]:
        """Retorna texto normalizado, ou None se não entendeu / sem áudio."""
        if audio is None:
            return None
        self.ultimo_erro = None
        t0 = time.perf_counter()
        segmentos = 0
        try:
            texto = ""
            for parte, sobreposto in self._segmentos(audio):
                if self.cancel_event is not None and self.cancel_event.is_set():
                    return None
                recebido = self.recognizer.recognize_google(
                    parte, language=self.idioma, endpoint="https://www.google.com/speech-api/v2/recognize")
                if self.cancel_event is not None and self.cancel_event.is_set():
                    return None
                if not isinstance(recebido, str) or not recebido.strip():
                    raise sr.UnknownValueError()
                texto = self._juntar(texto, recebido.strip(), sobreposto)
                segmentos += 1
        except sr.UnknownValueError:
            logger.debug("Áudio não compreendido pelo reconhecedor.")
            return None
        except sr.RequestError as exc:
            self.ultimo_erro = str(exc)
            logger.error("[VOICE] erro no serviço de reconhecimento: %s", exc)
            return None
        except Exception as exc:
            self.ultimo_erro = str(exc)
            logger.exception("[VOICE] erro inesperado no reconhecimento")
            return None
        finally:
            self.ultima_metrica = {"recognition_ms": (time.perf_counter() - t0) * 1000,
                                  "segments_completed": segmentos}
        resultado = texto.lower().strip()
        logger.info("[VOICE] reconhecimento em %.2fs", time.perf_counter() - t0)
        logger.info('[VOICE] texto: "%s"', resultado)
        return resultado
