import threading
from unittest.mock import Mock

from audio.captura import _StreamComNiveis, _CapturaCancelada
from audio.wake_word import detectar
from core.servico_api import ServicoApi, _OuvinteApi
from core.estados import Estado
import pytest


def test_wake_word_uses_complete_words_and_can_be_configured():
    assert detectar('workshop sobre automação')==(False,'')
    assert detectar('jarvis que horas são','jarvis')==(True,'que horas são')
    assert detectar('work que horas são','jarvis')==(False,'')


def test_capture_stops_at_pcm_boundary_without_closing_foreign_stream():
    stop=threading.Event();stop.set();stream=Mock()
    proxy=_StreamComNiveis(stream,lambda _:None,stop)
    with pytest.raises(_CapturaCancelada):proxy.read(512)
    stream.read.assert_not_called();stream.close.assert_not_called()


def test_desktop_allows_longer_phrases_without_changing_terminal_defaults():
    from audio.captura import ServicoCaptura
    desktop=ServicoApi(tts_enabled=False)._obter_orquestrador()._captura
    assert desktop.phrase_time_limit==300 and desktop.recognizer.pause_threshold==5.0
    assert ServicoCaptura().phrase_time_limit==300


def test_voice_requests_have_correlated_identifiers():
    listener=_OuvinteApi();listener.ao_estado(Estado.OUVINDO)
    listener.ao_transcricao('work que horas são')
    listener.ao_resposta({'status':'sucesso','mensagem':'12:00'})
    listener.ao_estado(Estado.IDLE)
    entries=listener.events_since(0)['events']
    transcription=next(e for e in entries if e['type']=='assistant.transcription')
    response=next(e for e in entries if e['type']=='assistant.response')
    assert transcription['request_id'] and transcription['request_id']==response['request_id']
