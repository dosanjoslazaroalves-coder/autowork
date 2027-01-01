"""Testes TTS sem reproduzir som no dispositivo."""
import types
from threading import Event
from unittest.mock import patch

import pytest

import audio.tts as tts


@pytest.fixture(autouse=True)
def saida_isolada(monkeypatch):
    monkeypatch.setattr(tts, "_saida", None)
    monkeypatch.setattr(tts, "_dispositivo_saida", None)
    monkeypatch.setattr(tts, "_temporizador_saida", None)
    monkeypatch.setattr(tts, "_preservar_saida_ociosa", lambda: None)
    yield
    tts._fechar_saida()


class Stream:
    def __init__(self, events, **kwargs):
        self.events = events

    def start(self):
        self.events.append("start")

    def stop(self):
        self.events.append("stop")

    def close(self):
        self.events.append("close")

    def write(self, data):
        self.events.append("write")


def test_protege_primeira_frase_curta_e_reusa_saida():
    events = []
    proxima_frase = Event()

    class Voice:
        def synthesize(self, text, syn_config):
            for indice in range(2):
                events.append("synth")
                if indice == 1:
                    proxima_frase.set()
                yield types.SimpleNamespace(sample_rate=22050, sample_channels=1, sample_width=2,
                                            audio_int16_bytes=b"\x00\x00" * 100)

    class Reproducao(Stream):
        def start(self):
            if "start" not in self.events:
                assert proxima_frase.is_set()
            super().start()

    niveis = []
    with patch.object(tts, "_obter_voz", return_value=Voice()) as voz, \
         patch("sounddevice.RawOutputStream", side_effect=lambda **kw: Reproducao(events, **kw)) as saida:
        assert tts.falar_com_niveis("Uma frase. Outra frase.", niveis.append)
        assert events == ["synth", "synth", "start", "write", "write", "stop"]
        assert not tts.obter_ultima_metrica()["saida_reutilizada"]
        proxima_frase.clear()
        assert tts.falar("Mais uma frase")
        assert voz.call_count == 2
        saida.assert_called_once()
        assert tts.obter_ultima_metrica()["saida_reutilizada"]
    assert niveis[-1] == 0.0


def test_reabre_saida_reutilizada_invalida():
    bloco = types.SimpleNamespace(sample_rate=22050, sample_channels=1, sample_width=2,
                                  audio_int16_bytes=b"\x00\x00" * 100)
    voz = types.SimpleNamespace(synthesize=lambda *args, **kwargs: iter((bloco,)))
    eventos = []
    primeira_saida, segunda_saida = Stream(eventos), Stream(eventos)
    with patch.object(tts, "_obter_voz", return_value=voz), \
         patch("sounddevice.RawOutputStream", side_effect=[primeira_saida, segunda_saida]) as saida:
        assert tts.falar("Olá")
        with patch.object(primeira_saida, "start", side_effect=RuntimeError("saída indisponível")):
            assert tts.falar("Oi")
        assert saida.call_count == 2
        assert eventos == ["start", "write", "stop", "close", "start", "write", "stop"]


def test_abertura_curta_comeca_mesmo_se_a_proxima_frase_atrasar():
    iniciou = Event()
    bloco = types.SimpleNamespace(sample_rate=22050, sample_channels=1, sample_width=2,
                                  audio_int16_bytes=b"\x00\x00" * 100)

    class Voice:
        def synthesize(self, text, syn_config):
            yield bloco
            assert iniciou.wait(1)
            yield bloco

    class Reproducao(Stream):
        def start(self):
            iniciou.set()
            super().start()

    eventos = []
    with patch.object(tts, "_obter_voz", return_value=Voice()), \
         patch("sounddevice.RawOutputStream", return_value=Reproducao(eventos)):
        assert tts.falar("Olá! Outra frase.")
    assert eventos == ["start", "write", "write", "stop"]


def test_carregamento_unico(monkeypatch, tmp_path):
    modelo = tmp_path / "modelo.onnx"
    modelo.touch()
    (tmp_path / "modelo.onnx.json").touch()
    monkeypatch.setattr(tts.config_tts, "MODEL_PATH", modelo)
    monkeypatch.setattr(tts, "_voice", None)
    with patch.object(tts, "_carregar_voz", return_value=object()) as load:
        assert tts._obter_voz() is tts._obter_voz()
        load.assert_called_once()


def test_precarrega_primeira_inferencia_sem_abertura_de_audio(monkeypatch, tmp_path):
    modelo = tmp_path / "modelo.onnx"
    modelo.touch()
    (tmp_path / "modelo.onnx.json").touch()
    monkeypatch.setattr(tts.config_tts, "MODEL_PATH", modelo)
    monkeypatch.setattr(tts, "_voice", None)
    frases = []

    class Voice:
        def synthesize(self, text, syn_config):
            frases.append(text)
            yield object()

    with patch.object(tts, "_carregar_voz", return_value=Voice()) as load, \
         patch("sounddevice.RawOutputStream") as saida:
        tts.precarregar()
        tts.precarregar()
        load.assert_called_once()
        saida.assert_not_called()
    assert frases == ["Olá."]


def test_reduz_silencio_das_bordas_e_preserva_o_audio_interno():
    import numpy as np

    taxa = tts.config_tts.SAMPLE_RATE
    antes = int(taxa * tts.config_tts.LEADING_PADDING_SECONDS)
    depois = int(taxa * tts.config_tts.TRAILING_PADDING_SECONDS)
    corte_maximo = int(taxa * tts.config_tts.MAX_EDGE_TRIM_SECONDS)
    silencio = np.zeros(taxa, dtype="<i2")
    frase = np.asarray([500, 0, 0, -500], dtype="<i2")
    longo = np.concatenate((silencio, frase, silencio))
    curto = np.concatenate((silencio[:antes + 100], frase, silencio[:depois + 110]))

    assert tts._reduzir_silencio_bordas(longo.tobytes()) == longo[corte_maximo:-corte_maximo].tobytes()
    assert tts._reduzir_silencio_bordas(curto.tobytes()) == curto[100:-110].tobytes()
    assert tts._reduzir_silencio_bordas(silencio.tobytes()) == silencio.tobytes()


def test_falar_vazio():
    assert tts.falar("") is None


def test_modelo_ausente(monkeypatch, tmp_path):
    monkeypatch.setattr(tts, "_voice", None)
    monkeypatch.setattr(tts.config_tts, "MODEL_PATH", tmp_path / "ausente.onnx")
    assert tts.falar("Olá") is False


def test_dispositivo_indisponivel():
    bloco = types.SimpleNamespace(sample_rate=22050, sample_channels=1, sample_width=2,
                                  audio_int16_bytes=b"\x00\x00" * 100)
    voz = types.SimpleNamespace(synthesize=lambda *args, **kwargs: iter((bloco,)))
    with patch.object(tts, "_obter_voz", return_value=voz), \
         patch("sounddevice.RawOutputStream", side_effect=RuntimeError("sem dispositivo")):
        assert tts.falar("Olá") is False


def test_falas_nao_sobrepoem():
    import threading
    import time
    estado = {"ativos": 0, "maximo": 0}
    class Voz:
        def synthesize(self, texto, syn_config):
            estado["ativos"] += 1
            estado["maximo"] = max(estado["maximo"], estado["ativos"])
            time.sleep(0.02)
            yield types.SimpleNamespace(sample_rate=22050, sample_channels=1, sample_width=2,
                                        audio_int16_bytes=b"\x00\x00" * 10)
            estado["ativos"] -= 1
    eventos = []
    with patch.object(tts, "_obter_voz", return_value=Voz()), \
         patch("sounddevice.RawOutputStream", side_effect=lambda **kw: Stream(eventos, **kw)):
        threads = [threading.Thread(target=tts.falar, args=("Olá",)) for _ in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join()
    assert estado["maximo"] == 1
