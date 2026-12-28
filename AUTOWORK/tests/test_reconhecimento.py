from __future__ import annotations

import subprocess
import sys
from unittest.mock import MagicMock, patch

import pytest
import speech_recognition as sr

from audio.reconhecimento import ServicoReconhecimento

def test_reconhecimento_sucesso() -> None:
    mock_recognizer = MagicMock(spec=sr.Recognizer)
    mock_recognizer.recognize_google.return_value = "hello world"
    servico = ServicoReconhecimento(mock_recognizer)

    mock_audio = sr.AudioData(b"\0\0" * 1600, 16000, 2)
    texto = servico.transcrever(mock_audio)

    assert texto == "hello world"

def test_reconhecimento_normaliza_texto() -> None:
    mock_recognizer = MagicMock(spec=sr.Recognizer)
    mock_recognizer.recognize_google.return_value = "  Abrir o Chrome  "
    servico = ServicoReconhecimento(mock_recognizer)

    texto = servico.transcrever(sr.AudioData(b"\0\0" * 1600, 16000, 2))

    assert texto == "abrir o chrome"
    assert mock_recognizer.recognize_google.call_args.kwargs == {"language": "pt-BR", "endpoint": "https://www.google.com/speech-api/v2/recognize"}

def test_reconhecimento_falha() -> None:
    mock_recognizer = MagicMock(spec=sr.Recognizer)
    mock_recognizer.recognize_google.side_effect = sr.UnknownValueError
    servico = ServicoReconhecimento(mock_recognizer)

    mock_audio = sr.AudioData(b"\0\0" * 1600, 16000, 2)
    texto = servico.transcrever(mock_audio)

    assert texto is None

def test_reconhecimento_erro_requisicao() -> None:
    """RequestError (rede/cota) não pode derrubar o assistente."""
    mock_recognizer = MagicMock(spec=sr.Recognizer)
    mock_recognizer.recognize_google.side_effect = sr.RequestError("sem internet")
    servico = ServicoReconhecimento(mock_recognizer)

    assert servico.transcrever(sr.AudioData(b"\0\0" * 1600, 16000, 2)) is None
    assert servico.ultimo_erro == "sem internet"

def test_transcrever_sem_audio() -> None:
    """Captura com timeout (None) é ignorada sem chamar o reconhecedor."""
    mock_recognizer = MagicMock(spec=sr.Recognizer)
    servico = ServicoReconhecimento(mock_recognizer)

    assert servico.transcrever(None) is None
    mock_recognizer.recognize_google.assert_not_called()


@pytest.mark.skipif(sys.platform != "win32", reason="Inicialização do conversor no Windows")
def test_reconhecimento_converte_flac_sem_herdar_stderr_no_windows() -> None:
    def reconhecer(audio, **_opcoes):
        assert audio.get_flac_data(convert_width=2).startswith(b"fLaC")
        return "que horas são agora"

    recognizer = MagicMock(spec=sr.Recognizer)
    recognizer.recognize_google.side_effect = reconhecer
    servico = ServicoReconhecimento(recognizer)
    flac = sr.get_flac_converter()

    with (
        patch("audio.reconhecimento.sr.get_flac_converter", return_value=flac),
        patch("audio.reconhecimento.subprocess.run", wraps=subprocess.run) as converter,
    ):
        assert servico.transcrever(sr.AudioData(b"\0\0" * 1600, 16000, 2)) == "que horas são agora"

    converter.assert_called_once()
    assert converter.call_args.kwargs["capture_output"] is True
    assert converter.call_args.kwargs["creationflags"] & subprocess.CREATE_NO_WINDOW
