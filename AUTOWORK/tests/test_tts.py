"""Testes TTS sem reproduzir som no dispositivo."""
import types
from unittest.mock import patch
import audio.tts as tts

class Stream:
    def __init__(self, events, **kwargs):
        self.events = events
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.events.append("close")
    def write(self, data):
        self.events.append("write")


def test_streaming_e_reuso():
    events = []
    class Voice:
        def synthesize(self, text, syn_config):
            for _ in range(2):
                events.append("synth")
                yield types.SimpleNamespace(sample_rate=22050, sample_channels=1, sample_width=2,
                                            audio_int16_bytes=b"\x00\x00" * 100)
    niveis = []
    with patch.object(tts, "_obter_voz", return_value=Voice()) as voz, \
         patch("sounddevice.RawOutputStream", side_effect=lambda **kw: Stream(events, **kw)):
        assert tts.falar_com_niveis("Uma frase. Outra frase.", niveis.append)
        assert events.index("write") < len(events) - 2
        assert events == ["synth", "write", "synth", "write", "close"]
        assert tts.falar("Mais uma frase")
        assert voz.call_count == 2
    assert niveis[-1] == 0.0


def test_carregamento_unico(monkeypatch, tmp_path):
    import piper
    modelo = tmp_path / "modelo.onnx"
    modelo.touch()
    (tmp_path / "modelo.onnx.json").touch()
    monkeypatch.setattr(tts.config_tts, "MODEL_PATH", modelo)
    monkeypatch.setattr(tts, "_voice", None)
    with patch.object(piper.PiperVoice, "load", return_value=object()) as load:
        assert tts._obter_voz() is tts._obter_voz()
        load.assert_called_once()


def test_falar_vazio():
    assert tts.falar("") is None


def test_modelo_ausente(monkeypatch, tmp_path):
    monkeypatch.setattr(tts, "_voice", None)
    monkeypatch.setattr(tts.config_tts, "MODEL_PATH", tmp_path / "ausente.onnx")
    assert tts.falar("Olá") is False


def test_dispositivo_indisponivel():
    voz = types.SimpleNamespace(synthesize=lambda *args, **kwargs: iter(()))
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
