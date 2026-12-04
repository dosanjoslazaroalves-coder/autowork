"""Regressões da auditoria: PCM e relógio de áudio simulados, sem ações reais."""
import struct
import threading
from unittest.mock import Mock

import pytest
import speech_recognition as sr

from audio.captura import ServicoCaptura
from audio.reconhecimento import ServicoReconhecimento
from interpretador import interpretar


class FontePCM(sr.AudioSource):
    SAMPLE_RATE = 16000
    SAMPLE_WIDTH = 2
    CHUNK = 160

    def __init__(self, partes, cancel=None, cancelar_em=None, desconectar_em=None):
        self.partes = partes
        self.lidos = 0
        self.stream = None
        self.fechada = False
        self.cancel = cancel
        self.cancelar_em = cancelar_em
        self.desconectar_em = desconectar_em

    def __enter__(self):
        self.stream = self
        return self

    def __exit__(self, *args):
        self.stream = None
        self.fechada = True

    def read(self, n):
        self.lidos += 1
        segundos = self.lidos / 100
        if self.desconectar_em and segundos >= self.desconectar_em:
            raise OSError('microfone desconectado')
        if self.cancelar_em and segundos >= self.cancelar_em:
            self.cancel.set()
        total = 0
        for duracao, amplitude in self.partes:
            total += duracao
            if segundos <= total:
                return struct.pack('<h', amplitude) * n
        return b''


def capturar(partes, **kwargs):
    c = ServicoCaptura(dynamic_energy_threshold=False)
    fonte = FontePCM(partes, cancel=c.cancel_event, **kwargs)
    c._microfone = fonte
    return c, fonte, c.capturar()


@pytest.mark.parametrize('pausa', [2, 4])
def test_pausas_nao_cortam_mensagem(pausa):
    _, f, audio = capturar([(3, 1000), (pausa, 0), (3, 1500), (6, 0)])
    assert audio.frame_data.count(struct.pack('<h', 1500)) >= 16000 * 2.9
    assert 11 + pausa <= f.lidos / 100 <= 11.05 + pausa
    assert f.fechada


def test_fala_curta_termina_apos_cinco_segundos_silencio():
    _, f, audio = capturar([(3, 1000), (10, 0)])
    assert 8 <= f.lidos / 100 <= 8.05
    assert len(audio.frame_data) / 32000 < 4
    assert f.fechada


@pytest.mark.parametrize('amplitude', [1000, 5000])
def test_cinco_minutos_e_ruido_continuo_tem_limite(amplitude):
    _, f, audio = capturar([(400, amplitude)])
    assert 300 <= f.lidos / 100 <= 300.03
    assert len(audio.frame_data) / 32000 <= 300
    assert f.fechada


def test_cancelamento_em_captura_libera_microfone():
    _, f, audio = capturar([(400, 1000)], cancelar_em=2)
    assert audio is None and f.fechada and f.lidos / 100 <= 2.02


def test_microfone_desconectado_libera_recurso():
    c = ServicoCaptura()
    fonte = FontePCM([(100, 1000)], desconectar_em=1)
    c._microfone = fonte
    with pytest.raises(OSError):
        c.capturar()
    assert fonte.fechada


def test_espera_inicial_separada_da_duracao_da_fala():
    c = ServicoCaptura(listen_timeout=1, dynamic_energy_threshold=False)
    fonte = FontePCM([(10, 0)])
    c._microfone = fonte
    assert c.capturar() is None
    assert fonte.lidos <= 100 and fonte.fechada
    assert c.phrase_time_limit == 300


def test_segmentos_cobrem_pcm_sem_lacunas_e_preservam_ordem():
    # 300 s de PCM indexável por segundo; não há pausas silenciosas.
    raw = b''.join(struct.pack('<h', 1000 + n) * 16000 for n in range(300))
    stt = ServicoReconhecimento(Mock())
    partes = list(stt._segmentos(sr.AudioData(raw, 16000, 2)))
    reunido = partes[0][0].frame_data
    for audio, sobreposto in partes[1:]:
        assert sobreposto
        assert reunido[-32000:] == audio.frame_data[:32000]
        reunido += audio.frame_data[32000:]
    assert reunido == raw
    assert all(len(a.frame_data) <= 25 * 32000 for a, _ in partes)


def test_texto_sobreposto_nao_duplica_fronteira():
    assert ServicoReconhecimento._juntar('abra o chrome e depois', 'e depois o spotify', True) == 'abra o chrome e depois o spotify'
    assert ServicoReconhecimento._juntar('teste teste', 'teste teste', False) == 'teste teste teste teste'


def test_falha_em_segmento_bloqueia_transcricao_parcial():
    r = Mock()
    r.recognize_google.side_effect = ['abra o chrome', sr.RequestError('offline')]
    stt = ServicoReconhecimento(r)
    assert stt.transcrever(sr.AudioData(b'\xe8\x03' * 16000 * 60, 16000, 2)) is None
    assert stt.ultimo_erro and stt.ultima_metrica['segments_completed'] == 1


def test_cancelamento_durante_api_descarta_resultado():
    stop = threading.Event()
    r = Mock()
    def resposta(*args, **kwargs):
        stop.set()
        return 'abra o chrome'
    r.recognize_google.side_effect = resposta
    stt = ServicoReconhecimento(r, cancel_event=stop)
    assert stt.transcrever(sr.AudioData(b'\xe8\x03' * 16000, 16000, 2)) is None


def test_wake_aceita_frase_longa_iniciada_na_janela_ativa(monkeypatch):
    from core.orquestrador import Orquestrador
    captura = Mock()
    captura.capturar.return_value = sr.AudioData(b'\0\0' * 1600, 16000, 2)
    captura.ultima_metrica = {'speech_start_monotonic': 100.0}
    stt = Mock()
    stt.transcrever.return_value = 'qual é a capital do brasil'
    orq = Orquestrador(captura, stt)
    orq._modo_ativo = True
    orq._ativo_ate = 180.0  # Ao término de uma fala de 300 s, já expirou.
    executar = Mock(return_value={'status': 'sucesso', 'falar': False})
    monkeypatch.setattr(orq, 'processar_comando', executar)
    orq._ciclo()
    executar.assert_called_once()


def test_hud_preserva_estados_distintos():
    from app import MAPA_ESTADO_UI
    from core.estados import Estado
    from interface.hud import ESTADOS_UI
    assert MAPA_ESTADO_UI[Estado.TRANSCREVENDO] == 'TRANSCRIBING'
    assert MAPA_ESTADO_UI[Estado.EXECUTANDO] == 'EXECUTING'
    assert MAPA_ESTADO_UI[Estado.SUCESSO] == 'SUCCESS'
    assert set(MAPA_ESTADO_UI.values()) <= set(ESTADOS_UI)


@pytest.mark.parametrize('frase,tipo', [
    ('Abra o Chrome', 'comando'),
    ('Por favor, poderia abrir o Chrome?', 'comando'),
    ('Como faço para abrir o Chrome?', 'conversa'),
    ('Não abra o Chrome', 'desconhecido'),
    ('Abra o Chrome e depois o Spotify', 'comando_complexo'),
    ('O que você sabe sobre Python?', 'conversa'),
    ('Explique como funciona uma inteligência artificial', 'conversa'),
    ('Abra aquele programa', 'desconhecido'),
    ('Quem é você?', 'conversa'),
    ('Apresente o projeto AUTOWORK', 'apresentacao'),
    ('Qual é a previsão do tempo?', 'clima'),
    ('Como abrir Chrome e depois Spotify?', 'conversa'),
    ('Explique o tempo de execução do Python', 'conversa'),
    ('O que é uma data em Python?', 'conversa'),
    ('Não abra Chrome e depois Spotify', 'desconhecido'),
])
def test_classificacao_sem_api_ou_automacao(monkeypatch, frase, tipo):
    def proibido(*args, **kwargs):
        raise AssertionError('API desnecessária para este caso determinístico')
    monkeypatch.setattr('providers.groq_client.gerar', proibido)
    monkeypatch.setattr('providers.ollama_local.resolver_intencao', proibido)
    resultado = interpretar(frase)
    assert resultado['tipo'] == tipo
    if tipo == 'comando_complexo':
        assert len(resultado['etapas']) == 2
        assert all(e['acao'] == 'abrir_aplicativo' for e in resultado['etapas'])
