"""Case store. Supabase Postgres when configured (Realtime pushes to the web app); otherwise a local SQLite file
with the same tables, and the web app polls."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from . import config

JSON_COLS = {"missing_evidence", "audit_result", "claim_check", "officer_action", "payload", "input_json", "output_json",
             "intake_state", "citations", "options", "content"}
# columns added in V2; old local databases get them on start
V2_CASE_COLS = {"user_id": "TEXT", "title": "TEXT DEFAULT 'New Complaint'", "intake_state": "TEXT DEFAULT '{}'"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalStore:
    kind = "local"

    def __init__(self, path=None):
        self.path = str(path or config.DATA_DIR / "steno.db")
        self.lock = threading.RLock()  # one shared connection: every read and write goes through this lock
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self._init_schema()

    def _all(self, sql: str, params=()):
        with self.lock:
            return self.db.execute(sql, params).fetchall()

    def _one(self, sql: str, params=()):
        with self.lock:
            return self.db.execute(sql, params).fetchone()

    def _init_schema(self):
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, parent_case_id TEXT, language TEXT DEFAULT 'kn',
          department TEXT DEFAULT 'electricity', card_id TEXT DEFAULT 'elec_billing_bescom_ka', status TEXT DEFAULT 'draft',
          next_actor TEXT DEFAULT 'citizen', docket_number TEXT, taluk TEXT, authority_name TEXT,
          missing_evidence TEXT DEFAULT '["bill_photo"]', audit_result TEXT DEFAULT '{}', claim_check TEXT DEFAULT '{}',
          officer_action TEXT DEFAULT '{}', voice_update_text TEXT, voice_update_audio_url TEXT,
          clock_offset_days INT DEFAULT 0, created_at TEXT, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS case_fields (id TEXT PRIMARY KEY, case_id TEXT, field_key TEXT, field_value TEXT,
          origin TEXT, confirmed INT DEFAULT 0, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS case_events (id TEXT PRIMARY KEY, case_id TEXT, event_type TEXT, event_source TEXT,
          payload TEXT DEFAULT '{}', created_at TEXT);
        CREATE TABLE IF NOT EXISTS agent_traces (id TEXT PRIMARY KEY, case_id TEXT, tool_name TEXT, input_json TEXT,
          output_json TEXT, latency_ms INT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS case_messages (id TEXT PRIMARY KEY, case_id TEXT, sender TEXT,
          message_type TEXT DEFAULT 'intake', content TEXT, audio_url TEXT, citations TEXT DEFAULT '[]',
          options TEXT DEFAULT '{}', created_at TEXT);
        CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
          user_id TEXT, doc_type TEXT NOT NULL, language TEXT NOT NULL, title TEXT, version INT DEFAULT 1,
          content TEXT DEFAULT '{}', created_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_documents_case ON documents(case_id);
        CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
        """)
        have = {r[1] for r in self._all("PRAGMA table_info(cases)")}
        for col, typ in V2_CASE_COLS.items():
            if col not in have:
                self.db.execute(f"ALTER TABLE cases ADD COLUMN {col} {typ}")
        self.db.commit()
        self._migrate_statuses()

    def _migrate_statuses(self):
        """v16 lifecycle: the old 'resolved' meant the citizen accepted (now 'closed'), 'waiting' meant the officer
        recorded a resolution (now 'resolved'), 'disputed' is now 'reopened'. Runs once (PRAGMA user_version)."""
        ver = self._one("PRAGMA user_version")[0]
        if ver >= 16:
            return
        with self.lock:
            self.db.execute("UPDATE cases SET status='closed' WHERE status='resolved'")
            self.db.execute("UPDATE cases SET status='resolved' WHERE status='waiting'")
            self.db.execute("UPDATE cases SET status='reopened' WHERE status='disputed'")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_cases_user ON cases(user_id)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_events_case ON case_events(case_id)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_messages_case ON case_messages(case_id)")
            self.db.execute("PRAGMA user_version = 16")
            self.db.commit()

    def _row(self, r: sqlite3.Row | None) -> Optional[dict]:
        if r is None:
            return None
        d = dict(r)
        for k in list(d):
            if k in JSON_COLS and isinstance(d[k], str):
                d[k] = json.loads(d[k])
            if k == "confirmed":
                d[k] = bool(d[k])
        return d

    def _insert(self, table: str, row: dict) -> dict:
        row = {k: (json.dumps(v, ensure_ascii=False) if k in JSON_COLS else v) for k, v in row.items()}
        cols = ",".join(row)
        with self.lock:
            self.db.execute(f"INSERT INTO {table} ({cols}) VALUES ({','.join('?' * len(row))})", list(row.values()))
            self.db.commit()
        return row

    def create_case(self, data: dict) -> dict:
        row = {"id": str(uuid.uuid4()), "created_at": now(), "updated_at": now(), "missing_evidence": ["bill_photo"],
               "audit_result": {}, "claim_check": {}, "officer_action": {}, "intake_state": {}, **data}
        self._insert("cases", row)
        return self.get_case(row["id"])

    def get_case(self, case_id: str) -> Optional[dict]:
        return self._row(self._one("SELECT * FROM cases WHERE id=?", (case_id,)))

    def update_case(self, case_id: str, patch: dict) -> dict:
        patch = {**patch, "updated_at": now()}
        vals = [json.dumps(v, ensure_ascii=False) if k in JSON_COLS else v for k, v in patch.items()]
        with self.lock:
            self.db.execute(f"UPDATE cases SET {','.join(f'{k}=?' for k in patch)} WHERE id=?", [*vals, case_id])
            self.db.commit()
        return self.get_case(case_id)

    def list_cases(self, limit: int = 100, user_id: Optional[str] = None) -> list[dict]:
        if user_id:
            rows = self._all("SELECT * FROM cases WHERE user_id=? ORDER BY updated_at DESC LIMIT ?",
                                   (user_id, limit))
        else:
            rows = self._all("SELECT * FROM cases ORDER BY updated_at DESC LIMIT ?", (limit,))
        return [self._row(r) for r in rows]

    def add_message(self, case_id: str, sender: str, content: str, message_type: str = "intake",
                    audio_url: Optional[str] = None, citations: Optional[list] = None,
                    options: Optional[dict] = None) -> dict:
        row = {"id": str(uuid.uuid4()), "case_id": case_id, "sender": sender, "message_type": message_type,
               "content": content, "audio_url": audio_url, "citations": citations or [], "options": options or {},
               "created_at": now()}
        self._insert("case_messages", row)
        return {**row}

    def list_messages(self, case_id: str) -> list[dict]:
        rows = self._all("SELECT * FROM case_messages WHERE case_id=? ORDER BY created_at, rowid",
                               (case_id,))
        return [self._row(r) for r in rows]

    def upsert_field(self, case_id: str, key: str, value: str, origin: str, confirmed: bool = False) -> dict:
        with self.lock:
            self.db.execute("DELETE FROM case_fields WHERE case_id=? AND field_key=?", (case_id, key))
            self.db.commit()
        row = {"id": str(uuid.uuid4()), "case_id": case_id, "field_key": key, "field_value": str(value),
               "origin": origin, "confirmed": int(confirmed), "updated_at": now()}
        self._insert("case_fields", row)
        return row

    def get_fields(self, case_id: str) -> list[dict]:
        rows = self._all("SELECT * FROM case_fields WHERE case_id=? ORDER BY updated_at", (case_id,))
        return [self._row(r) for r in rows]

    def confirm_fields(self, case_id: str, keys: Optional[list[str]] = None) -> None:
        with self.lock:
            if keys is None:
                self.db.execute("UPDATE case_fields SET confirmed=1 WHERE case_id=?", (case_id,))
            else:
                self.db.executemany("UPDATE case_fields SET confirmed=1 WHERE case_id=? AND field_key=?",
                                    [(case_id, k) for k in keys])
            self.db.commit()

    def add_event(self, case_id: str, event_type: str, source: str, payload: dict | None = None) -> dict:
        row = {"id": str(uuid.uuid4()), "case_id": case_id, "event_type": event_type, "event_source": source,
               "payload": payload or {}, "created_at": now()}
        self._insert("case_events", row)
        return row

    def list_events(self, case_id: str) -> list[dict]:
        rows = self._all("SELECT * FROM case_events WHERE case_id=? ORDER BY created_at", (case_id,))
        return [self._row(r) for r in rows]

    def add_trace(self, case_id: Optional[str], tool: str, inp: Any, out: Any, latency_ms: int) -> None:
        self._insert("agent_traces", {"id": str(uuid.uuid4()), "case_id": case_id, "tool_name": tool,
                                      "input_json": inp, "output_json": out, "latency_ms": latency_ms,
                                      "created_at": now()})

    def list_traces(self, case_id: str) -> list[dict]:
        rows = self._all("SELECT * FROM agent_traces WHERE case_id=? ORDER BY created_at", (case_id,))
        return [self._row(r) for r in rows]

    def add_document(self, data: dict) -> dict:
        row = {"id": str(uuid.uuid4()), "created_at": now(), **data}
        self._insert("documents", row)
        return self.get_document(row["id"])

    def get_document(self, doc_id: str) -> Optional[dict]:
        return self._row(self._one("SELECT * FROM documents WHERE id=?", (doc_id,)))

    def list_documents(self, case_id: Optional[str] = None, user_id: Optional[str] = None) -> list[dict]:
        if case_id:
            rows = self._all("SELECT * FROM documents WHERE case_id=? ORDER BY created_at", (case_id,))
        else:
            rows = self._all("SELECT * FROM documents WHERE user_id=? ORDER BY created_at DESC", (user_id,))
        return [self._row(r) for r in rows]


def _retry_dropped_connections() -> None:
    """Supabase closes idle HTTP/2 connections; postgrest only retries GETs, so a write on a stale pooled connection
    failed with 'Server disconnected' (a 500 for the citizen). A dropped connection means the request was not
    processed, so retry every method up to twice on a connection-level error."""
    import time as _t
    import postgrest._sync.request_builder as rb
    from httpx import NetworkError, RemoteProtocolError
    if getattr(rb, "_steno_patched", False):
        return
    original = rb.send_with_retry

    def send(req):
        for attempt in range(3):
            try:
                return original(req)
            except (NetworkError, RemoteProtocolError):
                if attempt == 2:
                    raise
                _t.sleep(0.2 * (attempt + 1))
    rb.send_with_retry = send
    rb._steno_patched = True


class SupabaseStore:
    kind = "supabase"

    def __init__(self):
        from supabase import create_client
        _retry_dropped_connections()
        self.sb = create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)

    def t(self, name):
        return self.sb.table(name)

    def create_case(self, data: dict) -> dict:
        return self.t("cases").insert(data).execute().data[0]

    def get_case(self, case_id: str) -> Optional[dict]:
        d = self.t("cases").select("*").eq("id", case_id).limit(1).execute().data
        return d[0] if d else None

    def update_case(self, case_id: str, patch: dict) -> dict:
        return self.t("cases").update({**patch, "updated_at": now()}).eq("id", case_id).execute().data[0]

    def list_cases(self, limit: int = 100, user_id: Optional[str] = None) -> list[dict]:
        q = self.t("cases").select("*")
        if user_id:
            q = q.eq("user_id", user_id)
        return q.order("updated_at", desc=True).limit(limit).execute().data

    def add_message(self, case_id, sender, content, message_type="intake", audio_url=None, citations=None,
                    options=None):
        return self.t("case_messages").insert({"case_id": case_id, "sender": sender, "message_type": message_type,
                                               "content": content, "audio_url": audio_url,
                                               "citations": citations or [], "options": options or {}}
                                              ).execute().data[0]

    def list_messages(self, case_id):
        return self.t("case_messages").select("*").eq("case_id", case_id).order("created_at").execute().data

    def upsert_field(self, case_id, key, value, origin, confirmed=False):
        self.t("case_fields").delete().eq("case_id", case_id).eq("field_key", key).execute()
        return self.t("case_fields").insert({"case_id": case_id, "field_key": key, "field_value": str(value),
                                             "origin": origin, "confirmed": confirmed}).execute().data[0]

    def get_fields(self, case_id):
        return self.t("case_fields").select("*").eq("case_id", case_id).order("updated_at").execute().data

    def confirm_fields(self, case_id, keys=None):
        q = self.t("case_fields").update({"confirmed": True}).eq("case_id", case_id)
        if keys is not None:
            q = q.in_("field_key", keys)
        q.execute()

    def add_event(self, case_id, event_type, source, payload=None):
        return self.t("case_events").insert({"case_id": case_id, "event_type": event_type, "event_source": source,
                                             "payload": payload or {}}).execute().data[0]

    def list_events(self, case_id):
        return self.t("case_events").select("*").eq("case_id", case_id).order("created_at").execute().data

    def add_trace(self, case_id, tool, inp, out, latency_ms):
        try:
            self.t("agent_traces").insert({"case_id": case_id, "tool_name": tool, "input_json": inp,
                                           "output_json": out, "latency_ms": latency_ms}).execute()
        except Exception:
            pass

    def list_traces(self, case_id):
        return self.t("agent_traces").select("*").eq("case_id", case_id).order("created_at").execute().data

    def add_document(self, data: dict) -> dict:
        return self.t("documents").insert(data).execute().data[0]

    def get_document(self, doc_id: str) -> Optional[dict]:
        d = self.t("documents").select("*").eq("id", doc_id).limit(1).execute().data
        return d[0] if d else None

    def list_documents(self, case_id: Optional[str] = None, user_id: Optional[str] = None) -> list[dict]:
        q = self.t("documents").select("*")
        if case_id:
            return q.eq("case_id", case_id).order("created_at").execute().data
        return q.eq("user_id", user_id).order("created_at", desc=True).execute().data


_store = None


def get_store():
    global _store
    if _store is None:
        _store = SupabaseStore() if config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY else LocalStore()
    return _store
