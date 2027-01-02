"""Local FastAPI bridge for the AUTOWORK desktop application."""

from __future__ import annotations

import logging
import os
import json
import sqlite3
import sys
if len(sys.argv) == 4 and sys.argv[1] == "--autowork-import-profile":
    from pathlib import Path
    from profile_migration import import_profile

    import_profile(Path(sys.argv[2]), Path(sys.argv[3]))
    raise SystemExit(0)
if "--diagnostico-chatbot" in sys.argv:
    if not getattr(sys, "frozen", False):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from providers.diagnostico_chatbot import diagnosticar
    print(json.dumps(diagnosticar(), ensure_ascii=True))
    raise SystemExit(0)
if "--autowork-uia-worker" in sys.argv:
    from sistema_toke.leitor_interface import main_worker
    main_worker()
    raise SystemExit(0)
import threading
import time
from hashlib import sha256
from pathlib import Path
from collections import OrderedDict
from hmac import compare_digest
from uuid import UUID, uuid4
from dataclasses import dataclass

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field, ConfigDict
from starlette.responses import JSONResponse

from service import AutoworkService, CoreUnavailable


LOGGER = logging.getLogger("autowork.api")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
from state_owner import StateOwner
_state_owner = StateOwner(os.environ["AUTOWORK_STATE_DIR"]) if os.environ.get("AUTOWORK_STATE_DIR") else None


class CommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    texto: str = Field(min_length=1, max_length=4000)
    attachment_ids: list[UUID] = Field(default_factory=list, max_length=4)
    allow_external: bool = False


@dataclass(frozen=True)
class ApiSettings:
    host: str = os.environ.get("AUTOWORK_API_HOST", "127.0.0.1")
    port: int = int(os.environ.get("AUTOWORK_API_PORT", "47100"))

    def validate(self) -> None:
        if self.host not in LOCAL_HOSTS:
            raise ValueError(
                "AUTOWORK_API_HOST must be a loopback address "
                "(127.0.0.1, localhost or ::1)"
            )
        if not 1 <= self.port <= 65535:
            raise ValueError("AUTOWORK_API_PORT must be between 1 and 65535")


service = AutoworkService()
from desktop_store import DesktopStore
from desktop_routes import make_router
desktop = DesktopStore(Path(os.environ["AUTOWORK_STATE_DIR"]) if os.environ.get("AUTOWORK_STATE_DIR") else None)
desktop.recover()
service.configure_desktop(desktop)
_operation_gate = threading.Lock()
_instance_id = str(uuid4())
_request_lock = threading.RLock()
_request_results: OrderedDict[str, dict[str, object]] = OrderedDict()
_MAX_REQUEST_RECORDS = 4096


class PersistentRequestRegistry:
    """Durable idempotency ledger; interrupted requests become non-replayable."""

    def __init__(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(directory / "requests.sqlite3", check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
        schema_version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if schema_version > 1:
            raise RuntimeError(f"Versão do registro local não suportada: {schema_version}")
        self._db.execute("BEGIN IMMEDIATE")
        try:
            if schema_version < 1:
                self._db.execute(
                    "CREATE TABLE IF NOT EXISTS desktop_requests ("
                    "request_id TEXT PRIMARY KEY, command_hash TEXT NOT NULL, state TEXT NOT NULL, "
                    "result_json TEXT, updated_at TEXT NOT NULL)"
                )
                self._db.execute("PRAGMA user_version=1")
            self._db.execute(
                "UPDATE desktop_requests SET state='unknown', updated_at=CURRENT_TIMESTAMP WHERE state='running'"
            )
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def reserve(self, request_id: str, text: str) -> tuple[str, dict[str, object] | None]:
        command_hash = sha256(text.encode("utf-8")).hexdigest()
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                existing = self._db.execute(
                    "SELECT command_hash, state, result_json FROM desktop_requests WHERE request_id=?",
                    (request_id,),
                ).fetchone()
                if existing:
                    if existing[0] != command_hash:
                        self._db.rollback()
                        return "conflict", None
                    if existing[1] == "completed" and existing[2]:
                        result = json.loads(existing[2])
                        self._db.commit()
                        return "completed", result
                    self._db.commit()
                    return "unknown", None

                count = self._db.execute("SELECT COUNT(*) FROM desktop_requests").fetchone()[0]
                if count >= _MAX_REQUEST_RECORDS:
                    self._db.rollback()
                    return "full", None
                self._db.execute(
                    "INSERT INTO desktop_requests(request_id, command_hash, state, updated_at) "
                    "VALUES (?, ?, 'running', CURRENT_TIMESTAMP)",
                    (request_id, command_hash),
                )
                self._db.commit()
                return "new", None
            except Exception:
                self._db.rollback()
                raise

    def complete(self, request_id: str, result: dict[str, object]) -> None:
        encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            self._db.execute(
                "UPDATE desktop_requests SET state='completed', result_json=?, updated_at=CURRENT_TIMESTAMP WHERE request_id=?",
                (encoded, request_id),
            )
            self._db.commit()

    def mark_unknown(self, request_id: str) -> None:
        with self._lock:
            self._db.execute(
                "UPDATE desktop_requests SET state='unknown', updated_at=CURRENT_TIMESTAMP WHERE request_id=?",
                (request_id,),
            )
            self._db.commit()

    def release(self, request_id: str) -> None:
        """Remove only a reserved request that the adapter never accepted."""
        with self._lock:
            self._db.execute(
                "DELETE FROM desktop_requests WHERE request_id=? AND state='running'",
                (request_id,),
            )
            self._db.commit()


_persistent_registry: PersistentRequestRegistry | None = None
_persistent_registry_error: Exception | None = None
if os.environ.get("AUTOWORK_STATE_DIR"):
    try:
        _persistent_registry = PersistentRequestRegistry(Path(os.environ["AUTOWORK_STATE_DIR"]))
    except Exception as exc:
        _persistent_registry_error = exc
        LOGGER.exception("Não foi possível abrir o registro durável de solicitações")
app = FastAPI(
    title="AUTOWORK Local API",
    version="0.5.0",
    docs_url=None,
    redoc_url=None,
)
app.include_router(make_router(service, desktop, _operation_gate))


@app.middleware("http")
async def require_local_session(request: Request, call_next):
    """Keep the loopback API private to the desktop process when configured."""
    client_host = request.client.host if request.client else ""
    if client_host not in LOCAL_HOSTS:
        return JSONResponse(status_code=403, content={"detail": "A API aceita somente conexões locais."})
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 7_100_000:
        return JSONResponse(status_code=413, content={"detail": "Corpo da solicitação excede o limite local."})
    expected = os.environ.get("AUTOWORK_SESSION_TOKEN", "")
    if not expected:
        return JSONResponse(status_code=503, content={"detail": "Autenticação local não configurada; API bloqueada."})
    supplied = request.headers.get("authorization", "")
    if not supplied.startswith("Bearer ") or not compare_digest(supplied[7:], expected):
        return JSONResponse(status_code=401, content={"detail": "Sessão local inválida."})
    if request.headers.get("x-autowork-protocol", "1") != "1":
        return JSONResponse(status_code=426, content={"detail": "Versão do protocolo incompatível."})
    if request.headers.get("origin"):
        return JSONResponse(status_code=403, content={"detail": "A API não aceita acesso direto de páginas web."})
    # Enforce the bound even with chunked transfer or a lying Content-Length.
    if request.method in {"POST", "PUT", "PATCH"}:
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 7_100_000:
                return JSONResponse(status_code=413, content={"detail": "Corpo excede o limite local."})
        request._body = bytes(body)
    return await call_next(request)


@app.exception_handler(ValueError)
async def invalid_value(_request, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.on_event("shutdown")
def shutdown_voice() -> None:
    """Libera o microfone antes de o sidecar terminar."""
    try:
        service.stop_voice()
        if service._core and service._core._orquestrador and service._core._orquestrador.agenda_local:
            service._core._orquestrador.agenda_local.stop.set()
    except Exception:
        LOGGER.exception("[FastAPI] Falha ao encerrar o ciclo de voz")


@app.get("/health")
def health() -> dict[str, object]:
    LOGGER.info("[FastAPI] GET /health")
    return service.health()


@app.get("/api/status")
def status() -> dict[str, object]:
    LOGGER.debug("[FastAPI] GET /api/status")
    return {**service.status(), "api": "online", "protocol": 1}


@app.get("/api/handshake")
def handshake():
    return {"protocol": 1, "application_version": "0.5.0", "instance_id": _instance_id,
            "transport": "loopback-http + Tauri Channels", "heartbeat_ms": 40,
            "features": ["events", "request-reconciliation", "durable-history", "local-attachments"]}


@app.get("/api/requests/{request_id}")
def request_status(request_id: UUID):
    rid = str(request_id)
    with _request_lock:
        if _persistent_registry is not None:
            with _persistent_registry._lock:
                row = _persistent_registry._db.execute(
                    "SELECT state,result_json FROM desktop_requests WHERE request_id=?", (rid,)).fetchone()
            return {"request_id": rid, "state": row[0] if row else "not_found",
                    "result": json.loads(row[1]) if row and row[1] else None}
        item = _request_results.get(rid, {})
        return {"request_id": rid, "state": item.get("state", "not_found"), "result": item.get("result")}


@app.post("/api/command")
def command(request: CommandRequest,
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> dict[str, object]:
    try:
        request_id = str(UUID(idempotency_key)) if idempotency_key else str(uuid4())
    except ValueError as exc:
        raise HTTPException(422, "Idempotency-Key deve ser um UUID válido.") from exc
    attachment_ids = [str(item) for item in request.attachment_ids]
    fingerprint = request.texto
    if attachment_ids:
        fingerprint += json.dumps({"attachments": attachment_ids, "external": request.allow_external}, sort_keys=True)
    with _request_lock:
        if _persistent_registry_error is not None:
            raise HTTPException(503, "Registro de segurança indisponível; comando bloqueado.")
        if _persistent_registry is not None:
            reservation, stored = _persistent_registry.reserve(request_id, fingerprint)
        else:
            previous = _request_results.get(request_id)
            reservation = ("conflict" if previous["text"] != fingerprint else previous["state"]) if previous else "new"
            stored = previous.get("result") if previous else None
            if not previous and len(_request_results) >= _MAX_REQUEST_RECORDS:
                reservation = "full"
        if reservation == "completed":
            return stored or {}
        if reservation == "conflict":
            raise HTTPException(409, "request_id já foi usado com outro comando.")
        if reservation == "full":
            raise HTTPException(503, "Registro de idempotência cheio. Os IDs existentes são preservados para impedir repetições.")
        if reservation != "new":
            raise HTTPException(409, {"request_id": request_id, "state": "unknown",
                                     "message": "Resultado incerto ou em andamento; o comando não será repetido."})
        if service.busy or not _operation_gate.acquire(blocking=False):
            if _persistent_registry:
                _persistent_registry.release(request_id)
            raise HTTPException(409, {"state": "busy", "message": "Núcleo ocupado. Pare o microfone ou aguarde a resposta; nenhuma ação foi enfileirada."})
        if _persistent_registry is None:
            _request_results[request_id] = {"text": fingerprint, "state": "running"}
    started = time.perf_counter()
    prepared = False
    try:
        for item in attachment_ids:
            attachment = desktop.attachment(item)
            if not attachment or attachment["conversation_id"] != desktop.active_id:
                raise ValueError("Anexo não pertence à conversa atual.")
        desktop.prepare(request_id, request.texto, attachment_ids, request.allow_external)
        prepared = True
        result = dict(service.command(request.texto, request_id=request_id))
        result["request_id"] = request_id
        result["duration_ms"] = (time.perf_counter() - started) * 1000
        try:
            desktop.finish(request_id, request.texto, result, result["duration_ms"])
        except Exception:
            LOGGER.exception("Falha na persistência de métricas; resultado executado preservado")
            result["storage_warning"] = "O resultado foi preservado no registro de segurança; a atualização do histórico falhou."
        with _request_lock:
            if _persistent_registry:
                _persistent_registry.complete(request_id, result)
            else:
                _request_results[request_id] = {"text": fingerprint, "state": "completed", "result": result}
        return result
    except CoreUnavailable as exc:
        with _request_lock:
            if _persistent_registry:
                _persistent_registry.release(request_id)
            else:
                _request_results.pop(request_id, None)
        if prepared:
            desktop.mark_unknown(request_id)
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        with _request_lock:
            if _persistent_registry:
                _persistent_registry.mark_unknown(request_id)
            else:
                _request_results[request_id]["state"] = "unknown"
        if prepared:
            desktop.mark_unknown(request_id)
        if isinstance(exc, ValueError):
            raise HTTPException(422, str(exc)) from exc
        LOGGER.exception("Resultado incerto request_id=%s", request_id)
        raise HTTPException(500, {"request_id": request_id, "state": "unknown",
                                 "message": "Erro interno. O comando não será repetido automaticamente."}) from exc
    finally:
        _operation_gate.release()


@app.get("/api/events")
def events(after: int = Query(default=0, ge=0)) -> dict[str, object]:
    """Return versioned core events and a current state snapshot for IPC relay."""
    snapshot = service.status()
    return {**service.events_since(after), "snapshot": {**snapshot, "api": "online", "protocol": 1}}


@app.post("/api/voice/start")
def voice_start() -> dict[str, object]:
    LOGGER.info("[FastAPI] POST /api/voice/start")
    if not _operation_gate.acquire(blocking=False):
        raise HTTPException(409, "Uma solicitação já está em processamento.")
    try:
        return service.start_voice()
    except CoreUnavailable as exc:
        LOGGER.error("[FastAPI] Núcleo AUTOWORK indisponível: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        LOGGER.exception("[FastAPI] Falha ao iniciar a voz")
        raise HTTPException(status_code=500, detail="Não foi possível iniciar a voz") from exc
    finally:
        _operation_gate.release()


@app.post("/api/voice/stop")
def voice_stop() -> dict[str, object]:
    LOGGER.info("[FastAPI] POST /api/voice/stop")
    try:
        return service.stop_voice()
    except CoreUnavailable as exc:
        LOGGER.error("[FastAPI] Núcleo AUTOWORK indisponível: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        LOGGER.exception("[FastAPI] Falha ao parar a voz")
        raise HTTPException(status_code=500, detail="Não foi possível parar a voz") from exc


def configure_logging() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    logging.basicConfig(
        level=os.environ.get("AUTOWORK_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def monitor_owner(server: uvicorn.Server) -> None:
    """Stop a desktop-owned sidecar on stdin shutdown or owner termination."""
    parent_pid = os.environ.get("AUTOWORK_PARENT_PID")
    if not parent_pid:
        return  # A manually started API has no desktop owner.
    import psutil

    try:
        owner = psutil.Process(int(parent_pid))
        owner_created = owner.create_time()
    except (ValueError, psutil.Error):
        LOGGER.exception("Processo proprietário indisponível; encerrando sidecar")
        server.should_exit = True
        return

    def watch_parent() -> None:
        while not server.should_exit:
            try:
                if not owner.is_running() or owner.create_time() != owner_created:
                    break
            except psutil.Error:
                break
            threading.Event().wait(0.5)
        if not server.should_exit:
            LOGGER.info("Desktop proprietário encerrou; desligando API")
            server.should_exit = True

    def watch_input() -> None:
        try:
            if sys.stdin is not None:
                for line in sys.stdin:
                    if line.strip() == "shutdown":
                        LOGGER.info("Encerramento solicitado pelo desktop proprietário")
                        server.should_exit = True
                        return
        except (OSError, ValueError):
            LOGGER.warning("Canal de controle stdin indisponível", exc_info=True)
        # EOF on the pipe is not an explicit shutdown request. The owner PID
        # watcher above is responsible for stopping the sidecar if Electron
        # really exits, while normal shutdown sends the explicit line above.

    threading.Thread(target=watch_parent, daemon=True, name="autowork-owner").start()
    threading.Thread(target=watch_input, daemon=True, name="autowork-control").start()


def main() -> None:
    configure_logging()
    settings = ApiSettings()
    settings.validate()
    if not os.environ.get("AUTOWORK_SESSION_TOKEN"):
        raise RuntimeError("Defina AUTOWORK_SESSION_TOKEN antes de iniciar a API local.")
    if not os.environ.get("AUTOWORK_STATE_DIR"):
        raise RuntimeError("Defina AUTOWORK_STATE_DIR para preservar os dados e impedir núcleos duplicados.")
    runtime_tts_enabled = os.environ.get("AUTOWORK_TTS_ENABLED", "1").lower() not in {"0", "false", "off", "no"}
    if runtime_tts_enabled:
        # As extensões nativas precisam ser inicializadas na thread principal.
        import numpy
        import sounddevice
        import piper
        LOGGER.info("Runtime nativo de áudio inicializado na thread principal")
    # Carregue o núcleo e extensões nativas na thread principal, antes de
    # anunciar prontidão HTTP. O primeiro comando não deve pagar esse custo
    # nem inicializar bibliotecas nativas em um worker concorrente.
    startup = service.status()
    # O desktop pode ativar a fala durante a sessão. Prepare o modelo
    # também com a fala do perfil desativada, sem abrir a saída de áudio.
    if runtime_tts_enabled and startup.get("ready"):
        from audio.tts import precarregar

        threading.Thread(target=precarregar, name="autowork-piper-preload", daemon=True).start()
    LOGGER.info("Núcleo inicializado: ready=%s state=%s", startup.get("ready"), startup.get("state"))
    LOGGER.info("[FastAPI] iniciando executável=%s cwd=%s PID=%s host=%s porta=%s owner=%s",
                sys.executable, os.getcwd(), os.getpid(), settings.host, settings.port,
                os.environ.get("AUTOWORK_PARENT_PID", "manual"))
    server = uvicorn.Server(uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=True,
        timeout_graceful_shutdown=5,
    ))
    monitor_owner(server)
    if not server.should_exit:
        server.run()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
