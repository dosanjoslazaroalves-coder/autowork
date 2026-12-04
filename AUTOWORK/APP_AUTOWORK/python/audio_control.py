"""Validated microphone preferences and short, local-only PCM input diagnostics."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class VoiceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    device_index: int | None = Field(default=None, ge=0, le=4096)
    energy_threshold: int = Field(default=200, ge=50, le=5000)
    dynamic_energy_threshold: bool = True
    pause_threshold: float = Field(default=5.0, ge=0.5, le=5)
    phrase_threshold: float = Field(default=0.3, ge=0.1, le=1)
    non_speaking_duration: float = Field(default=0.4, ge=0.1, le=1)
    timeout: float = Field(default=1.0, ge=0.5, le=5)
    phrase_time_limit: float = Field(default=300, ge=15, le=300)
    operation_timeout: float = Field(default=8, ge=3, le=30)
    wake_word: str = Field(default="work", min_length=2, max_length=32, pattern=r"^[\wÀ-ÿ -]+$")
    push_to_talk: bool = False
    tts_enabled: bool = True
    capture_profile_version: int = Field(default=1, ge=1, le=1)

    @model_validator(mode="after")
    def validate_pause(self):
        if self.non_speaking_duration > self.pause_threshold:
            raise ValueError("Silêncio anterior/posterior deve ser menor que a pausa de término.")
        return self


def stored_settings(store, tts_enabled=True):
    """Atualiza somente os defaults legados persistidos; preserva ajustes pessoais."""
    data = dict(store.get_setting("voice", {"tts_enabled": tts_enabled}))
    if "capture_profile_version" not in data:
        if data.get("pause_threshold") == 0.9:
            data["pause_threshold"] = 5.0
        if data.get("phrase_time_limit") == 45:
            data["phrase_time_limit"] = 300
    return VoiceSettings(**data)


def devices():
    import pyaudio
    audio = pyaudio.PyAudio()
    try:
        result = []
        for index in range(audio.get_device_count()):
            item = audio.get_device_info_by_index(index)
            if item.get("maxInputChannels", 0) > 0:
                result.append({"index": index, "name": item["name"],
                               "sample_rate": item["defaultSampleRate"], "channels": item["maxInputChannels"]})
        return result
    finally:
        audio.terminate()


def apply_settings(core, value: VoiceSettings):
    orchestrator = core._obter_orquestrador()
    capture = orchestrator._captura
    capture.device_index = value.device_index
    capture._microfone = None
    capture.listen_timeout = value.timeout
    capture.phrase_time_limit = value.phrase_time_limit
    for field in ["energy_threshold", "dynamic_energy_threshold", "pause_threshold", "phrase_threshold",
                  "non_speaking_duration", "operation_timeout"]:
        setattr(capture.recognizer, field, getattr(value, field))
    orchestrator.wake_word = value.wake_word if value.wake_word != "work" else None
    orchestrator.push_to_talk = value.push_to_talk
    orchestrator.tts_enabled = value.tts_enabled
    core._tts_enabled = value.tts_enabled


def test_input(core, calibrate=False):
    import time
    from audio.captura import _rms
    capture = core._obter_orquestrador()._captura
    start = time.perf_counter()
    if calibrate:
        capture.calibrar(duration=1.0)
        return {"calibrated": True, "energy_threshold": capture.recognizer.energy_threshold,
                "duration_ms": (time.perf_counter() - start) * 1000}
    levels = []
    with capture._obter_microfone() as source:
        for _ in range(max(1, round(source.SAMPLE_RATE / source.CHUNK))):
            levels.append(_rms(source.stream.read(source.CHUNK)) / 32768)
    return {"duration_ms": (time.perf_counter() - start) * 1000, "peak_rms": max(levels, default=0),
            "mean_rms": sum(levels) / max(1, len(levels)), "blocks": len(levels),
            "note": "Teste local de entrada; nenhuma transcrição ou transmissão externa."}
