"""Check the real transcription service and packaged core with synthesized speech."""
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from piper import PiperVoice
import speech_recognition as sr

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from audio.reconhecimento import ServicoReconhecimento


def load_sidecar_harness():
    specification = importlib.util.spec_from_file_location(
        "sidecar_validation", Path(__file__).with_name("validate-rebuilt-sidecar.py"),
    )
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module.Sidecar


def validate(core: Path, model: Path, report: dict):
    with model.open("rb") as source:
        assert hashlib.file_digest(source, "sha256").hexdigest() == (
            "75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc"
        ), "Unexpected packaged voice model"
    reference = report["reference"]
    voice = PiperVoice.load(model)
    chunks = list(voice.synthesize(reference))
    pcm = b"".join(chunk.audio_int16_bytes for chunk in chunks)
    assert pcm, "Piper returned no audio"
    audio = sr.AudioData(pcm, chunks[0].sample_rate, 2)
    report["synthesized"] = True
    logging.getLogger("audio.reconhecimento").disabled = True
    recognizer = sr.Recognizer()
    recognizer.operation_timeout = 12
    transcription = ServicoReconhecimento(recognizer)
    received = transcription.transcrever(audio)
    report["transcript"] = received
    report["providerResponded"] = transcription.ultimo_erro is None
    words = re.findall(r"\w+", (received or "").casefold())
    if words not in (["que", "horas", "são"], ["que", "horas", "são", "agora"]):
        report["result"] = "reference_not_recognized"
        return
    sidecar_class = load_sidecar_harness()
    with TemporaryDirectory(prefix="autowork-voice-synthetic-") as profile:
        state = Path(profile)
        server = sidecar_class(core, state, state / "no-credentials.env")
        try:
            response, result = server.command(received)
            assert response["http"] == 200 and result.get("acao") == "consultar_horario"
            assert result.get("status") == "sucesso"
            report["answer"] = result["mensagem"]
        finally:
            report["shutdown"] = server.close()
    report["result"] = "passed"


if __name__ == "__main__":
    executable, voice_model, evidence = map(Path, sys.argv[1:])
    result = {"input": "Piper synthetic audio in memory", "microphone": "not used", "reference": "Que horas são agora?"}
    try:
        validate(executable.resolve(), voice_model.resolve(), result)
    except Exception as error:
        result["result"] = "failed"
        result["errorType"] = type(error).__name__
    finally:
        text = json.dumps(result, ensure_ascii=False, indent=2)
        evidence.write_text(text, encoding="utf-8")
        print(text)
    sys.exit(result["result"] != "passed")
