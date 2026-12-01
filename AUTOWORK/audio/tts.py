"""Síntese local Piper com reprodução PCM incremental e serializada."""
from __future__ import annotations
import logging
import threading
import time
from typing import Callable, Optional
from audio import config_tts

logger = logging.getLogger(__name__)
OnNivelCallback = Callable[[float], None]
_lock = threading.Lock()
_voice = None
_ultima_metrica = {}


def _obter_voz():
    global _voice
    if _voice is None:
        caminho = config_tts.MODEL_PATH
        if not caminho.is_file() or not caminho.with_suffix(caminho.suffix + ".json").is_file():
            raise FileNotFoundError("Modelo Piper Faber ou arquivo de configuração ausente")
        from piper import PiperVoice
        inicio = time.perf_counter()
        _voice = PiperVoice.load(caminho, use_cuda=False)
        logger.info("Piper carregado em %.3f s", time.perf_counter() - inicio)
    return _voice


def obter_ultima_metrica():
    """Retorna medições da última fala; a síntese e a reprodução se intercalam."""
    return dict(_ultima_metrica)


def falar(texto: Optional[str], voice: Optional[str] = None, speed: Optional[float] = None) -> Optional[bool]:
    return _falar(texto, None)


def falar_com_niveis(texto: Optional[str], on_nivel: OnNivelCallback,
                     voice: Optional[str] = None, speed: Optional[float] = None) -> Optional[bool]:
    return _falar(texto, on_nivel)


def _falar(texto, on_nivel):
    if not texto or not texto.strip():
        return None
    # Uma resposta por vez; nunca acumula todas as amostras ou grava WAV.
    with _lock:
        inicio = time.perf_counter()
        metrica = {"carregamento_s": 0.0, "sintese_s": 0.0, "reproducao_s": 0.0,
                   "audio_s": 0.0, "primeiro_bloco_s": None, "inicio_reproducao_s": None}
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
            from piper import SynthesisConfig
            t = time.perf_counter()
            voz = _obter_voz()
            metrica["carregamento_s"] = time.perf_counter() - t
            config = SynthesisConfig(length_scale=config_tts.LENGTH_SCALE,
                                     noise_scale=config_tts.NOISE_SCALE,
                                     noise_w_scale=config_tts.NOISE_W_SCALE,
                                     volume=config_tts.VOLUME)
            partes = iter(voz.synthesize(texto.strip(), syn_config=config))
            with sd.RawOutputStream(samplerate=config_tts.SAMPLE_RATE, channels=1, dtype="int16") as stream:
                while True:
                    t = time.perf_counter()
                    try:
                        bloco = next(partes)
                    except StopIteration:
                        break
                    metrica["sintese_s"] += time.perf_counter() - t
                    if metrica["primeiro_bloco_s"] is None:
                        metrica["primeiro_bloco_s"] = time.perf_counter() - inicio
                    if (bloco.sample_rate, bloco.sample_channels, bloco.sample_width) != (config_tts.SAMPLE_RATE, 1, 2):
                        raise ValueError("Formato PCM inesperado no Piper")
                    if processo:
                        metrica["ram_max_amostrada_bytes"] = max(metrica["ram_max_amostrada_bytes"], processo.memory_info().rss)
                    pcm = bloco.audio_int16_bytes
                    if len(pcm) % 2:
                        raise ValueError("Áudio PCM incompleto")
                    metrica["audio_s"] += len(pcm) / (2 * config_tts.SAMPLE_RATE)
                    passo = max(2, int(config_tts.SAMPLE_RATE * config_tts.BLOCK_SECONDS) * 2)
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
                        stream.write(parte)
                        metrica["reproducao_s"] += time.perf_counter() - t
            if not metrica["audio_s"]:
                raise ValueError("Piper não gerou áudio")
            return True
        except Exception as exc:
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
            _ultima_metrica.clear()
            _ultima_metrica.update(metrica)
            logger.info("Piper métricas: %s", metrica)
