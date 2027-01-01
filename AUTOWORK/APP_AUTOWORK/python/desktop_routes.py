"""Strict desktop contracts, local data management and native-feature settings."""
from __future__ import annotations

import os
from functools import wraps
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from audio_control import VoiceSettings, stored_settings, apply_settings, devices, test_input
from attachments import store_attachment
from desktop_catalog import PLUGINS, SUGGESTIONS, catalog


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Title(Contract):
    title: str = Field(min_length=1, max_length=120)


class Memory(Contract):
    id: UUID | None = None
    content: str = Field(min_length=1, max_length=2000)
    source: str = Field(default="Informado pelo usuário", min_length=1, max_length=160)
    use_external: bool = False


class Favorite(Contract):
    id: UUID | None = None
    name: str = Field(min_length=1, max_length=80)
    command: str = Field(min_length=1, max_length=4000)
    manual_seconds: float | None = Field(default=None, gt=0, le=86400)
    shortcut: str = Field(default="", max_length=60)


class Enabled(Contract):
    enabled: bool


class Attachment(Contract):
    name: str = Field(min_length=1, max_length=180)
    base64: str = Field(min_length=4, max_length=7_000_000)


class ImportMessages(Contract):
    messages: list[dict] = Field(max_length=500)


def make_router(service, store, operation_gate):
    router = APIRouter(prefix="/api")

    def agenda():
        return service._load_core()._obter_orquestrador().agenda_local

    @router.get('/routines')
    def routines():
        return {'items': agenda().list(), 'aliases': agenda().aliases()}

    @router.post('/routines')
    def save_routine(value: dict):
        return agenda().save(**value)

    @router.post('/routines/plan')
    def plan_routine(value: dict):
        from core.acoes_locais import planejar
        text=str(value.get('text',''))
        from core.agenda_local import horario
        due,command=horario(text)
        action=planejar(command,agenda().aliases())
        return agenda().save(command,[action] if action else [{'kind':'command','text':command}],due.isoformat() if due else None)

    @router.post('/routines/change')
    def change_routine(value: dict):
        schedule = agenda()
        if value['operation'] == 'renomear':
            return schedule.rename(value['id'], value.get('title'))
        return schedule.update(value['id'], value['operation'])

    @router.post('/routines/alias')
    def save_alias(value: dict):
        agenda().alias(**value)
        return {'saved': True}

    def idle():
        if service.busy:
            raise HTTPException(409, "Aguarde o processamento e desative o microfone antes de alterar a sessão ou suas configurações.")

    def guarded(function):
        @wraps(function)
        def run(*args, **kwargs):
            if not operation_gate.acquire(blocking=False):
                raise HTTPException(409, "Outra solicitação está em processamento.")
            try:
                idle()
                return function(*args, **kwargs)
            finally:
                operation_gate.release()
        return run

    @router.get("/desktop")
    def desktop():
        from providers.diagnostico_chatbot import diagnosticar
        gemini = diagnosticar()
        return {"version": "0.5.6", "protocol": 1, "active_conversation": store.active_id,
                "conversations": store.conversations(limit=100), "messages": store.messages(),
                "favorites": store.favorites(), "attachments": store.attachments(),
                "suggestions": SUGGESTIONS, "plugins": catalog(store),
                "voice_settings": stored_settings(store, service._tts_enabled).model_dump(),
                "providers": {"groq_configured": bool(os.getenv("CHAVE_API_INTERPRETADOR")),
                              "gemini_eligible": gemini.get("habilitado", False),
                              "gemini_configured": gemini.get("chave_presente", False)}}

    @router.get("/conversations")
    def conversations(search: str = Query(default="", max_length=200), offset: int = Query(default=0, ge=0)):
        page_size = 100
        items = store.conversations(search, limit=page_size + 1, offset=offset)
        return {"items": items[:page_size], "next_offset": offset + page_size if len(items) > page_size else None}

    @router.post("/conversations")
    @guarded
    def new_conversation(value: Title):
        idle()
        return store.create_conversation(value.title)

    @router.post("/conversations/{conversation_id}/select")
    @guarded
    def select(conversation_id: UUID):
        idle()
        try:
            return store.select_conversation(str(conversation_id))
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    @router.patch("/conversations/{conversation_id}")
    def rename(conversation_id: UUID, value: Title):
        store.rename_conversation(str(conversation_id), value.title)
        return {"ok": True}

    @router.get("/messages")
    def messages(conversation_id: UUID | None = None, before: int | None = Query(default=None, ge=1),
                 limit: int = Query(default=100, ge=1, le=200)):
        return {"items": store.messages(str(conversation_id) if conversation_id else None, before, limit)}

    @router.get("/conversations/{conversation_id}/export")
    def export(conversation_id: UUID):
        items = store._rows("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at, rowid LIMIT 100000", (str(conversation_id),))
        return {"format": "autowork.conversation.v1", "conversation_id": str(conversation_id), "messages": items,
                "attachments": store.attachments(str(conversation_id))}

    @router.post("/messages/import")
    @guarded
    def import_legacy(value: ImportMessages):
        idle()
        if store.get_setting("legacy_imported", False):
            return {"imported": 0}
        imported = 0
        for item in value.messages:
            if item.get("role") in {"user", "assistant"} and isinstance(item.get("text"), str) and len(item["text"]) <= 20000:
                store.add_message(item["role"], item["text"], "legacy", status="imported")
                imported += 1
        store.set_setting("legacy_imported", True)
        return {"imported": imported}

    @router.get("/memory")
    def memory():
        return {"items": store.memories(), "integration": "Somente memórias autorizadas são usadas no contexto Gemini. Histórico é independente."}

    @router.post("/memory")
    def save_memory(value: Memory):
        return store.save_memory(value.content, value.source, value.use_external, str(value.id) if value.id else None)

    @router.delete("/memory/{item_id}")
    def delete_memory(item_id: UUID):
        store.delete_memory(str(item_id)); return {"ok": True}

    @router.post("/favorites")
    def save_favorite(value: Favorite):
        return store.save_favorite(value.name, value.command, value.manual_seconds, value.shortcut, str(value.id) if value.id else None)

    @router.delete("/favorites/{item_id}")
    def delete_favorite(item_id: UUID):
        store.delete_favorite(str(item_id)); return {"ok": True}

    @router.get("/productivity")
    def productivity():
        return store.productivity()

    @router.post("/plugins/{plugin_id}")
    @guarded
    def plugin(plugin_id: str, value: Enabled):
        idle()
        if plugin_id not in {p["id"] for p in PLUGINS}:
            raise HTTPException(404, "Plugin integrado não encontrado. Código externo não é carregado.")
        store.set_plugin(plugin_id, value.enabled)
        return {"items": catalog(store)}

    @router.get("/audio/devices")
    def input_devices():
        try:
            return {"items": devices()}
        except Exception as exc:
            raise HTTPException(503, "Microfone indisponível. O chat manual permanece disponível.") from exc

    @router.put("/audio/settings")
    @guarded
    def audio_settings(value: VoiceSettings):
        idle()
        if value.device_index is not None and value.device_index not in {d["index"] for d in devices()}:
            raise HTTPException(422, "Dispositivo de entrada não encontrado.")
        apply_settings(service._load_core(), value)
        store.set_setting("voice", value.model_dump())
        return value.model_dump()

    @router.post("/audio/test")
    @guarded
    def audio_test():
        idle()
        try:
            return test_input(service._load_core())
        except Exception as exc:
            raise HTTPException(503, "Não foi possível capturar áudio. Verifique o dispositivo e a permissão do Windows.") from exc

    @router.post("/audio/calibrate")
    @guarded
    def calibrate():
        idle()
        try:
            result = test_input(service._load_core(), calibrate=True)
            settings = stored_settings(store)
            settings.energy_threshold = min(5000, max(50, round(result["energy_threshold"])))
            store.set_setting("voice", settings.model_dump())
            return result
        except Exception as exc:
            raise HTTPException(503, "Calibração indisponível; o chat manual continua disponível.") from exc

    @router.post("/attachments")
    @guarded
    def upload(value: Attachment):
        idle()
        try:
            return store_attachment(store, value.name, value.base64)
        except (ValueError, UnicodeError, OSError) as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(422, "Arquivo inválido ou incompatível com o extrator local. Nenhum conteúdo foi executado ou enviado.") from exc

    @router.delete("/attachments/{item_id}")
    def remove_attachment(item_id: UUID):
        item = store.attachment(str(item_id))
        if item and item["request_id"]:
            raise HTTPException(409, "Anexo já associado ao histórico. Sua associação é preservada.")
        with store.lock, store.db:
            store.db.execute("DELETE FROM attachments WHERE id=?", (str(item_id),))
        if store.directory:
            (store.directory / "attachments" / str(item_id)).unlink(missing_ok=True)
        return {"ok": True}

    @router.post("/tasks/cancel")
    def cancel():
        core = service._load_core()
        orchestrator = core._obter_orquestrador()
        result = orchestrator._processar_controle_tarefa("cancelar tudo")
        return result or {"status": "unsupported", "mensagem": "Não há sequência cancelável. Ações já concluídas não são revertidas."}

    return router
