import os
from uuid import UUID

import pytest

os.environ.setdefault("AUTOWORK_TTS_ENABLED", "0")
os.environ.setdefault("AUTOWORK_SESSION_TOKEN", "test-only-local-session")

from fastapi.testclient import TestClient

import api as api_module
from api import PersistentRequestRegistry, app
from core.estados import Estado
from core.servico_api import _EVENT_REQUEST_ID, _OuvinteApi
from service import AutoworkService
from uuid import uuid4


client = TestClient(app, client=("127.0.0.1", 50000), headers={"Authorization": "Bearer test-only-local-session"})


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "AUTOWORK"
    assert response.json()["protocol"] == 1


@pytest.mark.parametrize("runtime_enabled", [True, False])
def test_piper_preloads_at_startup_even_with_profile_voice_off(
    monkeypatch, tmp_path, runtime_enabled
) -> None:
    from threading import Event, current_thread

    from audio import tts

    warmed = Event()
    worker_names = []

    def preload():
        worker_names.append(current_thread().name)
        warmed.set()

    def run(server):
        if runtime_enabled:
            assert warmed.wait(2), "Piper was not scheduled during startup"
            assert worker_names == ["autowork-piper-preload"]

    monkeypatch.setenv("AUTOWORK_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("AUTOWORK_TTS_ENABLED", "1" if runtime_enabled else "0")
    monkeypatch.setattr(tts, "precarregar", preload)
    monkeypatch.setattr(
        api_module.service, "status", lambda: {"ready": True, "state": "IDLE", "tts_enabled": False}
    )
    monkeypatch.setattr(api_module, "monitor_owner", lambda server: None)
    monkeypatch.setattr(api_module.uvicorn.Server, "run", run)

    api_module.main()

    assert warmed.is_set() is runtime_enabled


def test_status_reports_local_services() -> None:
    response = client.get("/api/status")
    body = response.json()
    assert response.status_code == 200
    assert body["api"] == "online"
    assert body["autowork"] == "online"
    assert body["mode"] == "local"


@pytest.mark.parametrize(
    ("configured_name", "expected"),
    [(None, "adm"), ("   ", "adm"), ("  Lu  ", "Lu")],
)
def test_desktop_personality_uses_the_accounts_preferred_name(
    monkeypatch, configured_name, expected
) -> None:
    if configured_name is None:
        monkeypatch.delenv("AUTOWORK_PREFERRED_NAME", raising=False)
    else:
        monkeypatch.setenv("AUTOWORK_PREFERRED_NAME", configured_name)
    core = AutoworkService()._load_core()
    saudacao = core._obter_orquestrador().personalidade.saudar()
    assert f", {expected}." in saudacao


def test_command_uses_real_autowork_core() -> None:
    response = client.post("/api/command", json={"texto": "que horas são"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "sucesso"
    assert body["acao"] == "consultar_horario"
    assert body["estado"] == "SUCESSO"


def test_command_real_utf8_and_packaged_data() -> None:
    response = client.post("/api/command", json={"texto": "que horas são em Tóquio"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "sucesso"
    assert body["acao"] == "consultar_horario"
    assert "Tóquio" in body["mensagem"]
    assert body["estado"] == "SUCESSO"


def test_command_converts_sao_paulo_to_tokyo_on_the_next_day(monkeypatch) -> None:
    def fail_geocoding(*args):
        raise AssertionError("A conversão de fuso deve usar apenas os dados locais.")

    monkeypatch.setattr("modules.localizacao.localizacao.localizar_nominatim", fail_geocoding)
    response = client.post(
        "/api/command",
        json={"texto": "Converta 15h de São Paulo em 28/12/2026 para Tóquio"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "sucesso"
    assert body["acao"] == "converter_horario"
    assert body["dados"]["convertido"] == "03:00"
    assert body["dados"]["data_origem"] == "2026-12-28"
    assert body["dados"]["data_destino"] == "2026-12-29"
    assert body["mensagem"] == "15:00 de 28/12/2026 em São Paulo corresponde a 03:00 de 29/12/2026 em Tóquio."


def test_command_converts_time_with_minutes_and_iso_date() -> None:
    response = client.post(
        "/api/command",
        json={"texto": "Work, por favor, converta 15:30 horas de São Paulo para Tóquio em 2026-12-28."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "sucesso"
    assert body["acao"] == "converter_horario"
    assert body["dados"]["convertido"] == "03:30"
    assert body["dados"]["data_destino"] == "2026-12-29"


def test_command_validation() -> None:
    for text in ("", "   ", "a" * 4001):
        assert client.post("/api/command", json={"texto": text}).status_code == 422


def test_status_ready_after_real_command() -> None:
    client.post("/api/command", json={"texto": "que dia é hoje"})
    status = client.get("/api/status").json()
    assert status["core"] == "online"
    assert status["ready"] is True
    assert status["state"] == "IDLE"
    assert status["last_transcript"] == "que dia é hoje"


def test_voice_endpoints_delegate_to_real_service(monkeypatch) -> None:
    monkeypatch.setattr(api_module.service, "start_voice", lambda: {"voice_running": True, "state": "OUVINDO"})
    monkeypatch.setattr(api_module.service, "stop_voice", lambda: {"voice_running": False, "state": "IDLE"})

    started = client.post("/api/voice/start")
    stopped = client.post("/api/voice/stop")

    assert started.status_code == 200
    assert started.json()["voice_running"] is True
    assert stopped.status_code == 200
    assert stopped.json()["voice_running"] is False


def test_command_idempotency_returns_original_result(monkeypatch) -> None:
    api_module._request_results.clear()
    calls: list[tuple[str, str | None]] = []

    def process(text: str, request_id: str | None = None) -> dict[str, object]:
        calls.append((text, request_id))
        return {"status": "sucesso", "mensagem": "Concluído"}

    monkeypatch.setattr(api_module.service, "command", process)
    request_id = "31bcfb57-6cdd-4f25-b597-b239e9074131"
    headers = {"Idempotency-Key": request_id}
    first = client.post("/api/command", json={"texto": "teste"}, headers=headers)
    replay = client.post("/api/command", json={"texto": "teste"}, headers=headers)

    assert first.status_code == 200
    assert replay.status_code == 200
    assert replay.json() == first.json()
    assert calls == [("teste", str(UUID(request_id)))]

    reused = client.post("/api/command", json={"texto": "outro"}, headers=headers)
    assert reused.status_code == 409


def test_api_requires_desktop_session_token_when_configured(monkeypatch) -> None:
    monkeypatch.setenv("AUTOWORK_SESSION_TOKEN", "desktop-session-secret")

    assert client.get("/health").status_code == 401
    assert client.get("/health", headers={"Authorization": "Bearer wrong"}).status_code == 401
    authorized = client.get("/health", headers={"Authorization": "Bearer desktop-session-secret"})
    assert authorized.status_code == 200


def test_events_endpoint_returns_versioned_snapshot(monkeypatch) -> None:
    monkeypatch.setenv("AUTOWORK_SESSION_TOKEN", "test-only-local-session")
    monkeypatch.setattr(api_module.service, "status", lambda: {"state": "IDLE", "ready": True})
    monkeypatch.setattr(api_module.service, "events_since", lambda cursor: {
        "version": 1,
        "cursor": cursor + 1,
        "dropped": 0,
        "events": [{"version": 1, "event_id": cursor + 1, "type": "assistant.state_changed"}],
    })

    response = client.get("/api/events?after=4")
    assert response.status_code == 200
    assert response.json()["version"] == 1
    assert response.json()["cursor"] == 5
    assert response.json()["snapshot"]["state"] == "IDLE"


def test_persistent_request_registry_keeps_completed_result(tmp_path) -> None:
    registry = PersistentRequestRegistry(tmp_path)
    request_id = "8f0c6b67-4a53-4a1d-90cf-836139a7a0d7"

    assert registry.reserve(request_id, "que horas são") == ("new", None)
    result = {"status": "sucesso", "mensagem": "10:00"}
    registry.complete(request_id, result)

    reopened = PersistentRequestRegistry(tmp_path)
    state, stored = reopened.reserve(request_id, "que horas são")
    assert state == "completed"
    assert stored == result
    assert reopened.reserve(request_id, "outro comando")[0] == "conflict"


def test_persistent_request_registry_marks_interrupted_result_unknown(tmp_path) -> None:
    registry = PersistentRequestRegistry(tmp_path)
    request_id = "ac731882-25f0-4e5b-9ab8-c3609532bb28"
    assert registry.reserve(request_id, "abrir navegador") == ("new", None)

    # Opening a second registry models recovery after an unexpected process exit.
    recovered = PersistentRequestRegistry(tmp_path)
    assert recovered.reserve(request_id, "abrir navegador")[0] == "unknown"


def test_persistent_request_registry_releases_known_unaccepted_request(tmp_path) -> None:
    registry = PersistentRequestRegistry(tmp_path)
    request_id = "bb0c6a96-7faa-46ea-b078-d29ffb03458c"
    assert registry.reserve(request_id, "abrir navegador") == ("new", None)
    registry.release(request_id)
    assert registry.reserve(request_id, "abrir navegador") == ("new", None)


def test_core_events_are_versioned_and_audio_is_normalized() -> None:
    listener = _OuvinteApi()
    listener.ao_estado(Estado.OUVINDO)
    listener.ao_nivel(2500)
    token = _EVENT_REQUEST_ID.set("31bcfb57-6cdd-4f25-b597-b239e9074131")
    try:
        listener.ao_transcricao("Olá AUTOWORK")
    finally:
        _EVENT_REQUEST_ID.reset(token)

    snapshot = listener.snapshot()
    event_batch = listener.events_since(0)
    assert snapshot["audio_level"] == 2500 / 32768
    assert event_batch["version"] == 1
    assert event_batch["events"][-1]["type"] == "assistant.transcription"
    assert event_batch["events"][-1]["request_id"] == "31bcfb57-6cdd-4f25-b597-b239e9074131"


def test_one_hundred_requests_replay_without_reprocessing(monkeypatch) -> None:
    api_module._request_results.clear()
    calls: list[str] = []
    monkeypatch.setattr(api_module.service, "command", lambda text, request_id=None: calls.append(text) or {"status": "sucesso"})
    requests = [(str(uuid4()), f"solicitação {index}") for index in range(100)]

    for request_id, text in requests:
        response = client.post("/api/command", json={"texto": text}, headers={"Idempotency-Key": request_id})
        assert response.status_code == 200
    for request_id, text in requests:
        response = client.post("/api/command", json={"texto": text}, headers={"Idempotency-Key": request_id})
        assert response.status_code == 200

    assert len(calls) == 100


def test_event_journal_bounds_one_thousand_state_updates() -> None:
    listener = _OuvinteApi()
    for _ in range(1000):
        listener.ao_estado(Estado.IDLE)

    batch = listener.events_since(0)
    assert batch["cursor"] == 1000
    assert batch["dropped"] == 488
    assert len(batch["events"]) == 512


def test_voice_busy_returns_conflict(monkeypatch) -> None:
    def busy():
        raise ValueError("Resposta de voz em reprodução")
    monkeypatch.setattr(api_module.service, "start_voice", busy)
    response = client.post("/api/voice/start")
    assert response.status_code == 409
    assert response.json()["detail"] == "Resposta de voz em reprodução"
