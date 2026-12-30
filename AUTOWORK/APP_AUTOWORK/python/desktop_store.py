"""Bounded local desktop data; never imports an executor or a provider."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


class DesktopStore:
    def __init__(self, directory: Path | None = None):
        self.directory = directory
        if directory:
            directory.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(directory / "desktop.sqlite3") if directory else ":memory:",
                                  check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > 1:
            raise RuntimeError("Banco desktop de uma versão posterior; dados preservados.")
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
            role TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL,
            request_id TEXT, status TEXT NOT NULL, created_at TEXT NOT NULL,
            action TEXT, UNIQUE(request_id, role));
          CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation_id, created_at);
          CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS memories (
            id TEXT PRIMARY KEY, content TEXT NOT NULL, source TEXT NOT NULL,
            use_external INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS favorites (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, command TEXT NOT NULL,
            manual_seconds REAL, shortcut TEXT NOT NULL DEFAULT '');
          CREATE TABLE IF NOT EXISTS plugins (id TEXT PRIMARY KEY, enabled INTEGER NOT NULL);
          CREATE TABLE IF NOT EXISTS attachments (
            id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
            name TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL, content TEXT,
            status TEXT NOT NULL, created_at TEXT NOT NULL, request_id TEXT);
          CREATE TABLE IF NOT EXISTS tasks (
            request_id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL, command TEXT NOT NULL,
            status TEXT NOT NULL, action TEXT, confirmed INTEGER NOT NULL DEFAULT 0,
            duration_ms REAL NOT NULL DEFAULT 0, manual_seconds REAL, created_at TEXT NOT NULL);
          PRAGMA user_version=1;
        """)
        self.request_attachments = {}  # one operation at a time; cleared at completion
        self.voice_requests = {}
        if not self.conversations():
            self.create_conversation()

    def _rows(self, sql, args=()):
        with self.lock:
            return [dict(row) for row in self.db.execute(sql, args).fetchall()]

    def get_setting(self, key, default=None):
        rows = self._rows("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def set_setting(self, key, value):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))
        return value

    @property
    def active_id(self):
        return self.get_setting("active_conversation")

    def conversations(self, search="", limit=100, offset=0):
        return self._rows("SELECT c.*, (SELECT count(*) FROM messages m WHERE m.conversation_id=c.id) AS count "
                          "FROM conversations c WHERE c.title LIKE ? OR EXISTS "
                          "(SELECT 1 FROM messages m WHERE m.conversation_id=c.id AND m.text LIKE ?) "
                          "ORDER BY c.created_at DESC, c.id DESC LIMIT ? OFFSET ?",
                          (f"%{search}%", f"%{search}%", limit, offset))

    def create_conversation(self, title="Nova conversa"):
        if self._rows("SELECT count(*) AS n FROM conversations")[0]["n"] >= 5000:
            raise ValueError("Limite de 5000 conversas atingido. Exporte os dados antes de continuar.")
        item = {"id": str(uuid4()), "title": title[:120], "created_at": now()}
        with self.lock, self.db:
            self.db.execute("INSERT INTO conversations VALUES (:id,:title,:created_at)", item)
        self.set_setting("active_conversation", item["id"])
        return item

    def select_conversation(self, conversation_id):
        rows = self._rows("SELECT * FROM conversations WHERE id=?", (conversation_id,))
        if not rows:
            raise ValueError("Conversa não encontrada.")
        self.set_setting("active_conversation", conversation_id)
        return rows[0]

    def rename_conversation(self, conversation_id, title):
        with self.lock, self.db:
            self.db.execute("UPDATE conversations SET title=? WHERE id=?", (title, conversation_id))

    def messages(self, conversation_id=None, before=None, limit=100):
        conversation_id = conversation_id or self.active_id
        return list(reversed(self._rows("SELECT rowid AS cursor, * FROM messages WHERE conversation_id=? "
                           "AND rowid < ? ORDER BY rowid DESC LIMIT ?",
                           (conversation_id, int(before) if before is not None else 9223372036854775807, limit))))

    def prepare(self, request_id, text, attachment_ids=(), allow_external=False):
        self.request_attachments[request_id] = {"ids": list(attachment_ids), "allow_external": allow_external}
        self.add_message("user", text, "text", request_id, status="pending")
        with self.lock, self.db:
            for attachment_id in attachment_ids:
                self.db.execute("UPDATE attachments SET request_id=? WHERE id=?", (request_id, attachment_id))

    def add_message(self, role, text, source, request_id=None, status="completed", action=None):
        if not text:
            return
        with self.lock, self.db:
            # Bound growth without silently deleting personal messages.
            if self.db.execute("SELECT count(*) FROM messages").fetchone()[0] >= 100000:
                raise ValueError("Limite local de mensagens atingido; exporte o histórico.")
            self.db.execute("INSERT OR IGNORE INTO messages VALUES (?,?,?,?,?,?,?,?,?)",
                            (str(uuid4()), self.active_id, role, str(text)[:20000], source,
                             request_id, status, now(), action))

    def record_event(self, event):
        rid = event.get("request_id")
        payload = event.get("payload", {})
        if event["type"] == "assistant.transcription":
            source = "text" if rid in self.request_attachments else "voice"
            self.add_message("user", payload.get("text"), source, rid)
            if source == "voice" and rid:
                if len(self.voice_requests) >= 512:
                    self.voice_requests.pop(next(iter(self.voice_requests)))
                self.voice_requests[rid] = (payload.get("text", ""), time.perf_counter())
        elif event["type"] == "assistant.response":
            result = payload.get("result", {})
            if rid and not result.get("status"):
                return  # transient waiting feedback is not the final answer
            tts_error = result.get("status") == "erro_tts"
            self.add_message("assistant", result.get("mensagem"), "core", None if tts_error else rid,
                             result.get("status", "completed"), result.get("acao"))
            if rid in self.voice_requests and not tts_error:
                text, started = self.voice_requests.pop(rid)
                self.finish(rid, text, result, (time.perf_counter() - started) * 1000)
            if rid and not tts_error:
                with self.lock, self.db:
                    self.db.execute("UPDATE messages SET status=?,action=? WHERE request_id=? AND role='user'",
                                    (result.get("status", "completed"), result.get("acao"), rid))

    def finish(self, request_id, text, result, duration_ms):
        confirmed = result.get("confirmado") is True and result.get("status") == "sucesso"
        manual = self._rows("SELECT manual_seconds FROM favorites WHERE command=? AND manual_seconds IS NOT NULL LIMIT 1", (text,))
        with self.lock, self.db:
            self.db.execute("INSERT OR IGNORE INTO tasks VALUES (?,?,?,?,?,?,?,?,?)",
                            (request_id, self.active_id, text[:4000], result.get("status", "unknown"),
                             result.get("acao"), int(confirmed), duration_ms,
                             manual[0]["manual_seconds"] if manual else None, now()))
            self.db.execute("UPDATE messages SET status=? WHERE request_id=? AND role='user'",
                            (result.get("status", "unknown"), request_id))
        self.request_attachments.pop(request_id, None)

    def mark_unknown(self, request_id):
        with self.lock, self.db:
            self.db.execute("UPDATE messages SET status='unknown' WHERE request_id=? AND role='user'", (request_id,))
        self.request_attachments.pop(request_id, None)

    def recover(self):
        with self.lock, self.db:
            self.db.execute("UPDATE messages SET status='unknown' WHERE status='pending'")

    def memories(self):
        return self._rows("SELECT * FROM memories ORDER BY updated_at DESC LIMIT 200")

    def save_memory(self, content, source, use_external=False, memory_id=None):
        memory_id = memory_id or str(uuid4())
        if len(self.memories()) >= 200 and not self._rows("SELECT id FROM memories WHERE id=?", (memory_id,)):
            raise ValueError("Limite de 200 memórias atingido.")
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO memories VALUES (?,?,?,?,?)",
                            (memory_id, content, source, int(use_external), now()))
        return {"id": memory_id}

    def delete_memory(self, memory_id):
        with self.lock, self.db:
            self.db.execute("DELETE FROM memories WHERE id=?", (memory_id,))

    def favorites(self):
        return self._rows("SELECT * FROM favorites ORDER BY name LIMIT 200")

    def save_favorite(self, name, command, manual_seconds=None, shortcut="", favorite_id=None):
        if len(self.favorites()) >= 200 and not favorite_id:
            raise ValueError("Limite de 200 favoritos atingido.")
        item = {"id": favorite_id or str(uuid4()), "name": name, "command": command,
                "manual_seconds": manual_seconds, "shortcut": shortcut}
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO favorites VALUES (:id,:name,:command,:manual_seconds,:shortcut)", item)
        return item

    def delete_favorite(self, favorite_id):
        with self.lock, self.db:
            self.db.execute("DELETE FROM favorites WHERE id=?", (favorite_id,))

    def plugin_enabled(self, plugin_id):
        rows = self._rows("SELECT enabled FROM plugins WHERE id=?", (plugin_id,))
        return bool(rows[0]["enabled"]) if rows else True

    def set_plugin(self, plugin_id, enabled):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO plugins VALUES (?,?)", (plugin_id, int(enabled)))

    def productivity(self):
        totals = self._rows("SELECT count(*) AS total, sum(confirmed) AS confirmed, "
                            "sum(CASE WHEN status='sucesso' THEN 1 ELSE 0 END) AS successful, "
                            "avg(duration_ms) AS average_ms, "
                            "sum(CASE WHEN confirmed=1 AND manual_seconds IS NOT NULL "
                            "THEN max(0,manual_seconds-duration_ms/1000) ELSE NULL END) AS saved_seconds FROM tasks")[0]
        totals["success_rate"] = totals["successful"] / totals["total"] if totals["total"] else None
        totals["recent"] = self._rows("SELECT * FROM tasks ORDER BY created_at DESC LIMIT 30")
        totals["frequent"] = self._rows("SELECT command,count(*) AS uses FROM tasks GROUP BY command ORDER BY uses DESC LIMIT 10")
        totals["recent_apps"] = self._rows("SELECT command,max(created_at) AS last_used FROM tasks "
                                          "WHERE action='abrir_app' AND confirmed=1 GROUP BY command ORDER BY last_used DESC LIMIT 8")
        return totals

    def attachment(self, attachment_id):
        rows = self._rows("SELECT * FROM attachments WHERE id=?", (attachment_id,))
        return rows[0] if rows else None

    def attachments(self, conversation_id=None):
        return self._rows("SELECT id,name,mime,size,status,request_id,created_at FROM attachments WHERE conversation_id=? "
                          "ORDER BY created_at DESC LIMIT 1000", (conversation_id or self.active_id,))

    def conversation_context(self):
        from core.servico_api import _EVENT_REQUEST_ID
        rid = _EVENT_REQUEST_ID.get()
        recent = self.messages(limit=24)
        # The current user message is added by Chatbot.enviar exactly once.
        history = [{"role": m["role"], "content": m["text"]} for m in recent
                   if m["request_id"] != rid and m["status"] in {"sucesso", "completed"}]
        memory = [m["content"] for m in self.memories() if m["use_external"]]
        selected = self.request_attachments.get(rid, {})
        attached = [self.attachment(a) for a in selected.get("ids", [])]
        return {"history": history[-20:], "memories": memory,
                "attachments": [a for a in attached if a], "allow_external": selected.get("allow_external", False)}
