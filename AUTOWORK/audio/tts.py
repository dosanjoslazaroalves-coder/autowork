"""Síntese local Piper com reprodução PCM incremental e serializada."""
from __future__ import annotations
import json
import logging
import os
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Optional
from audio import config_tts

logger = logging.getLogger(__name__)
OnNivelCallback = Callable[[float], None]
_lock = threading.Lock()
_voice = None
_saida = None
_dispositivo_saida = None
_temporizador_saida = None
_ultima_metrica = {}


def _dados_espeak(diretorio: Path) -> Path:
    if not (diretorio / "phontab").is_file():
        raise FileNotFoundError("Arquivos de pronúncia do eSpeak ausentes")
    if os.name == "nt" and not str(diretorio).isascii():
        from win32api import GetShortPathName

        # O eSpeak usa a API de arquivos estreita no Windows.
        diretorio = Path(GetShortPathName(str(diretorio)))
        if not str(diretorio).isascii():
            raise OSError("O eSpeak precisa de um caminho de dados sem caracteres acentuados")
    return diretorio


def _carregar_voz(caminho):
    from onnxruntime import InferenceSession, SessionOptions
    from piper import PiperVoice
    from piper.config import PiperConfig
    from piper.phonemize_espeak import ESPEAK_DATA_DIR

    diretorio_espeak = _dados_espeak(ESPEAK_DATA_DIR)
    configuracao = caminho.with_suffix(caminho.suffix + ".json")
    with configuracao.open(encoding="utf-8") as arquivo:
        voz_config = PiperConfig.from_dict(json.load(arquivo))
    opcoes = SessionOptions()
    opcoes.intra_op_num_threads = min(config_tts.INFERENCE_THREADS, os.cpu_count() or 1)
    opcoes.add_session_config_entry("session.intra_op.allow_spinning", "0")
    sessao = InferenceSession(str(caminho), sess_options=opcoes, providers=["CPUExecutionProvider"])
    return PiperVoice(session=sessao, config=voz_config, espeak_data_dir=diretorio_espeak)


def _obter_voz():
    global _voice
    if _voice is None:
        caminho = config_tts.MODEL_PATH
        if not caminho.is_file() or not caminho.with_suffix(caminho.suffix + ".json").is_file():
            raise FileNotFoundError("Modelo Piper Faber ou arquivo de configuração ausente")
        inicio = time.perf_counter()
        _voice = _carregar_voz(caminho)
        logger.info("Piper carregado em %.3f s", time.perf_counter() - inicio)
    return _voice


def obter_ultima_metrica():
    """Retorna medições da última fala; a síntese e a reprodução se intercalam."""
    return dict(_ultima_metrica)


def _configurar_sintese():
    from piper import SynthesisConfig

    return SynthesisConfig(length_scale=config_tts.LENGTH_SCALE,
                           noise_scale=config_tts.NOISE_SCALE,
                           noise_w_scale=config_tts.NOISE_W_SCALE,
                           volume=config_tts.VOLUME)


def precarregar():
    """Prepara o modelo e a primeira inferência, sem reproduzir áudio."""
    with _lock:
        if _voice is not None:
            return
        try:
            voz = _obter_voz()
            next(iter(voz.synthesize("Olá.", syn_config=_configurar_sintese())), None)
        except Exception as exc:
            logger.warning("Não foi possível preparar a voz Piper antecipadamente: %s", exc)


def _reduzir_silencio_bordas(pcm):
    import numpy as np

    amostras = np.frombuffer(pcm, dtype="<i2")
    limite = config_tts.EDGE_SILENCE_LEVEL
    audivel = np.flatnonzero((amostras > limite) | (amostras < -limite))
    if not audivel.size:
        return pcm
    taxa = config_tts.SAMPLE_RATE
    corte_maximo = int(taxa * config_tts.MAX_EDGE_TRIM_SECONDS)
    antes = min(corte_maximo, max(0, audivel[0] - int(taxa * config_tts.LEADING_PADDING_SECONDS)))
    depois = min(corte_maximo, max(0, amostras.size - 1 - audivel[-1]
                                   - int(taxa * config_tts.TRAILING_PADDING_SECONDS)))
    return pcm[antes * 2:(amostras.size - depois) * 2]


def _proximo_pcm(partes):
    inicio = time.perf_counter()
    bloco = next(partes, None)
    if bloco is None:
        return None, 0.0, 0.0
    if (bloco.sample_rate, bloco.sample_channels, bloco.sample_width) != (config_tts.SAMPLE_RATE, 1, 2):
        raise ValueError("Formato PCM inesperado no Piper")
    pcm = bloco.audio_int16_bytes
    if len(pcm) % 2:
        raise ValueError("Áudio PCM incompleto")
    ajustado = _reduzir_silencio_bordas(pcm)
    silencio_removido = (len(pcm) - len(ajustado)) / (2 * config_tts.SAMPLE_RATE)
    return ajustado, time.perf_counter() - inicio, silencio_removido


def _fechar_saida():
    global _saida, _dispositivo_saida
    saida = _saida
    _saida = _dispositivo_saida = None
    if saida is not None:
        try:
            saida.close()
        except Exception:
            logger.debug("Falha ao fechar a saída de áudio", exc_info=True)


def _fechar_saida_ociosa():
    global _temporizador_saida
    with _lock:
        if _temporizador_saida is threading.current_thread():
            _temporizador_saida = None
            _fechar_saida()


def _obter_saida(sd):
    global _saida, _dispositivo_saida, _temporizador_saida
    if _temporizador_saida is not None:
        _temporizador_saida.cancel()
        _temporizador_saida = None
    dispositivo = sd.default.device[1]
    reutilizada = _saida is not None and _dispositivo_saida == dispositivo
    if not reutilizada:
        _fechar_saida()
        _saida = sd.RawOutputStream(device=dispositivo, samplerate=config_tts.SAMPLE_RATE,
                                    channels=1, dtype="int16")
        _dispositivo_saida = dispositivo
    return _saida, reutilizada


def _iniciar_saida(sd, saida, reutilizada):
    try:
        saida.start()
    except Exception:
        if not reutilizada:
            raise
        # Um dispositivo desconectado pode invalidar uma saída entre respostas.
        _fechar_saida()
        saida, reutilizada = _obter_saida(sd)
        saida.start()
    return saida, reutilizada


def _preservar_saida_ociosa():
    global _temporizador_saida
    _temporizador_saida = threading.Timer(config_tts.OUTPUT_IDLE_SECONDS, _fechar_saida_ociosa)
    _temporizador_saida.daemon = True
    _temporizador_saida.start()


def falar(texto: Optional[str], voice: Optional[str] = None, speed: Optional[float] = None) -> Optional[bool]:
    return _falar(texto, None)


def falar_com_niveis(texto: Optional[str], on_nivel: OnNivelCallback,
                     voice: Optional[str] = None, speed: Optional[float] = None) -> Optional[bool]:
    return _falar(texto, on_nivel)


def _falar(texto, on_nivel):
    global _ultima_metrica
    if not texto or not texto.strip():
        return None
    inicio = time.perf_counter()
    # Serialize respostas e limite a síntese a duas frases à frente.
    with _lock:
        metrica = {"carregamento_s": 0.0, "sintese_s": 0.0, "reproducao_s": 0.0,
                   "audio_s": 0.0, "primeiro_bloco_s": None, "inicio_reproducao_s": None,
                   "espera_tts_s": time.perf_counter() - inicio, "espera_entre_frases_s": 0.0,
                   "silencio_removido_s": 0.0, "abertura_saida_s": 0.0,
                   "saida_reutilizada": False, "subfluxos_audio": 0}
        processo = None
        cpu_inicio = 0.0
        try:
            import psutil
            processo = psutil.Process()
            cpu = processo.cpu_times()
            cpu_inicio = cpu.user + cpu.system
            metrica["ram_inicial_bytes"] = processo.memory_info().rss
            metrica["ram_max_amostrada_bytes"] = metrica["ram_inicial_bytes"]
        except Exception:
            pass
        try:
            import numpy as np
            import sounddevice as sd
            t = time.perf_counter()
            voz = _obter_voz()
            metrica["carregamento_s"] = time.perf_counter() - t
            partes = iter(voz.synthesize(texto.strip(), syn_config=_configurar_sintese()))
            taxa = config_tts.SAMPLE_RATE
            passo = max(2, int(taxa * config_tts.BLOCK_SECONDS) * 2)
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="autowork-piper") as worker:
                fila = deque(worker.submit(_proximo_pcm, partes) for _ in range(2))
                t = time.perf_counter()
                stream, reutilizada = _obter_saida(sd)
                metrica["abertura_saida_s"] = time.perf_counter() - t
                pcm, sintese_s, silencio_s = fila.popleft().result()
                if not pcm:
                    raise ValueError("Piper não gerou áudio")
                metrica["primeiro_bloco_s"] = time.perf_counter() - inicio
                fila.append(worker.submit(_proximo_pcm, partes))
                if not reutilizada and len(pcm) < 2 * taxa * config_tts.SHORT_PHRASE_SECONDS:
                    # Na primeira abertura, dê uma folga curta à síntese.
                    try:
                        fila[0].result(timeout=config_tts.SHORT_PHRASE_LOOKAHEAD_SECONDS)
                    except TimeoutError:
                        pass
                stream, metrica["saida_reutilizada"] = _iniciar_saida(sd, stream, reutilizada)

                while pcm is not None:
                    metrica["sintese_s"] += sintese_s
                    metrica["silencio_removido_s"] += silencio_s
                    metrica["audio_s"] += len(pcm) / (2 * taxa)
                    if processo:
                        metrica["ram_max_amostrada_bytes"] = max(
                            metrica["ram_max_amostrada_bytes"], processo.memory_info().rss)
                    for pos in range(0, len(pcm), passo):
                        parte = pcm[pos:pos + passo]
                        if metrica["inicio_reproducao_s"] is None:
                            metrica["inicio_reproducao_s"] = time.perf_counter() - inicio
                        if on_nivel:
                            amostras = np.frombuffer(parte, dtype="<i2").astype("float32") / 32768
                            try:
                                on_nivel(float(np.sqrt(np.mean(amostras * amostras))))
                            except Exception:
                                logger.debug("Erro ao reportar nível de áudio", exc_info=True)
                        t = time.perf_counter()
                        if stream.write(parte):
                            metrica["subfluxos_audio"] += 1
                        metrica["reproducao_s"] += time.perf_counter() - t
                    espera = time.perf_counter()
                    pcm, sintese_s, silencio_s = fila.popleft().result()
                    if pcm is not None:
                        metrica["espera_entre_frases_s"] += time.perf_counter() - espera
                        fila.append(worker.submit(_proximo_pcm, partes))
                stream.stop()
            if not metrica["audio_s"]:
                raise ValueError("Piper não gerou áudio")
            _preservar_saida_ociosa()
            return True
        except Exception as exc:
            _fechar_saida()
            logger.error("Falha no Piper TTS: %s", exc)
            return False
        finally:
            if on_nivel:
                try:
                    on_nivel(0.0)
                except Exception:
                    pass
            metrica["total_s"] = time.perf_counter() - inicio
            if processo:
                try:
                    metrica["ram_max_amostrada_bytes"] = max(metrica["ram_max_amostrada_bytes"], processo.memory_info().rss)
                    cpu = processo.cpu_times()
                    metrica["cpu_percent_um_nucleo"] = 100 * (cpu.user + cpu.system - cpu_inicio) / max(metrica["total_s"], 1e-9)
                except Exception:
                    pass
            metrica["rtf_sintese"] = (metrica["sintese_s"] / metrica["audio_s"] if metrica["audio_s"] else None)
            _ultima_metrica = metrica
            logger.info("Piper métricas: %s", metrica)
