"""Persistência do notifica-hub — SQLite (WAL) com transações atômicas (A22).

Tabelas:
- messages: cada envio pedido, com estado explícito (máquina de estados) e
  idempotência por chave (A22).
- audit: trilha de auditoria append-only com hash chain (B6) — ver audit.py.
- templates: modelos de mensagem por canal.

Nenhum dado sensível em texto claro além do necessário: o corpo da mensagem é
guardado para retentativa e reprocessamento da DLQ (é o dado do próprio
operador, no banco local dele); o log e a auditoria guardam só metadados
mascarados (A11).
"""

from __future__ import annotations

import functools
import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    idempotency_key TEXT UNIQUE,
    channel TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT,
    body TEXT NOT NULL,
    template TEXT,
    variables_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'queued',
    attempts INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 3,
    next_attempt_at REAL,
    last_error TEXT,
    provider_message_id TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    sent_at REAL
);

CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    message_id TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS templates (
    name TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    subject_template TEXT NOT NULL DEFAULT '',
    body_template TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_status_next ON messages(status, next_attempt_at);
CREATE INDEX IF NOT EXISTS idx_messages_channel ON messages(channel);
CREATE INDEX IF NOT EXISTS idx_audit_message ON audit(message_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit(action);
"""

# Máquina de estados explícita (A22). Transições válidas:
#   queued -> sending -> sent | retry | dead
#   retry  -> sending -> sent | retry | dead
#   dead   -> queued   (reprocessamento manual da DLQ)
#   sent   -> (terminal)
VALID_STATUSES = {"queued", "sending", "sent", "retry", "dead"}

DEFAULT_TEMPLATES: list[dict[str, str]] = [
    {
        "name": "boas-vindas",
        "channel": "email",
        "subject_template": "Bem-vindo(a), {{ nome }}!",
        "body_template": (
            "Olá, {{ nome }}!\n\n"
            "Seja bem-vindo(a) à {{ empresa }}. Sua conta foi criada com sucesso.\n\n"
            "Qualquer dúvida, responda este e-mail.\n\n"
            "Equipe {{ empresa }}"
        ),
    },
    {
        "name": "codigo-verificacao",
        "channel": "email",
        "subject_template": "Seu código de verificação: {{ codigo }}",
        "body_template": (
            "Olá!\n\n"
            "Seu código de verificação é: {{ codigo }}\n\n"
            "Ele expira em {{ minutos }} minutos. Não compartilhe este código com ninguém.\n\n"
            "Se não foi você quem pediu, ignore esta mensagem."
        ),
    },
    {
        "name": "lembrete-pagamento",
        "channel": "whatsapp",
        "subject_template": "",
        "body_template": (
            "Olá, {{ nome }}! Passando para lembrar que a fatura {{ fatura }} "
            "no valor de R$ {{ valor }} vence em {{ vencimento }}. "
            "Qualquer dúvida, fale com a gente por aqui."
        ),
    },
    {
        "name": "aviso-geral",
        "channel": "telegram",
        "subject_template": "",
        "body_template": "Aviso: {{ mensagem }}",
    },
]


def _locked(method):
    """Serializa o acesso à conexão SQLite compartilhada (A22/B6).

    Uma única conexão com check_same_thread=False sem lock quebra sob
    concorrência real (threadpool da API + worker): exceções do sqlite
    e cadeia de auditoria corrompida. Todo método público do Store e
    toda escrita da auditoria passam pelo mesmo RLock.
    """

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)

    return wrapper


class Store:
    """Acesso ao banco. Uma conexão por Store, serializada por RLock."""

    def __init__(self, db_path: str | Path) -> None:
        self.lock = threading.RLock()
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self._seed_templates()

    def _seed_templates(self) -> None:
        now = time.time()
        for tpl in DEFAULT_TEMPLATES:
            self.conn.execute(
                "INSERT OR IGNORE INTO templates "
                "(name, channel, subject_template, body_template, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    tpl["name"],
                    tpl["channel"],
                    tpl["subject_template"],
                    tpl["body_template"],
                    now,
                    now,
                ),
            )
        self.conn.commit()

    # -- mensagens ----------------------------------------------------------

    @_locked
    def create_message(
        self,
        *,
        channel: str,
        recipient: str,
        subject: str | None,
        body: str,
        template: str | None,
        variables: dict[str, str],
        idempotency_key: str | None,
        max_retries: int,
    ) -> dict[str, Any]:
        now = time.time()
        message_id = uuid.uuid4().hex
        try:
            self.conn.execute(
                "INSERT INTO messages (id, idempotency_key, channel, recipient, subject, "
                "body, template, variables_json, status, attempts, max_retries, "
                "next_attempt_at, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'queued', 0, ?, ?, ?, ?)",
                (
                    message_id,
                    idempotency_key,
                    channel,
                    recipient,
                    subject,
                    body,
                    template,
                    json.dumps(variables, ensure_ascii=False),
                    max_retries,
                    now,
                    now,
                    now,
                ),
            )
            self.conn.commit()
        except sqlite3.IntegrityError as exc:
            # Chave de idempotência duplicada: quem chama decide (A22).
            raise ValueError("idempotency_key já existe") from exc
        row = self.get_message(message_id)
        if row is None:
            raise RuntimeError("mensagem criada não encontrada no banco")
        return row

    @_locked
    def get_message(self, message_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        return dict(row) if row else None

    @_locked
    def get_by_idempotency_key(self, key: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM messages WHERE idempotency_key = ?", (key,)
        ).fetchone()
        return dict(row) if row else None

    @_locked
    def update_message(self, message_id: str, **fields: Any) -> None:
        if not fields:
            return
        current = self.get_message(message_id)
        if current is None:
            raise KeyError(f"mensagem não encontrada: {message_id}")
        allowed = (
            "status",
            "attempts",
            "next_attempt_at",
            "last_error",
            "provider_message_id",
            "sent_at",
        )
        merged = {key: fields.get(key, current[key]) for key in allowed}
        if merged["status"] not in VALID_STATUSES:
            raise ValueError(f"status inválido: {merged['status']}")
        merged["updated_at"] = time.time()
        # SQL 100% estática (nenhuma concatenação de nome de coluna): os
        # valores vão por placeholder e as colunas são fixas. O Semgrep
        # sinalizou a versão anterior (string + assignments) — a correção é
        # estrutural, não um noqa. Campos não passados mantêm o valor atual.
        self.conn.execute(
            "UPDATE messages SET status = ?, attempts = ?, next_attempt_at = ?, "
            "last_error = ?, provider_message_id = ?, sent_at = ?, "
            "updated_at = ? WHERE id = ?",
            (
                merged["status"],
                merged["attempts"],
                merged["next_attempt_at"],
                merged["last_error"],
                merged["provider_message_id"],
                merged["sent_at"],
                merged["updated_at"],
                message_id,
            ),
        )
        self.conn.commit()

    @_locked
    def list_messages(
        self,
        *,
        status: str | None = None,
        channel: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM messages WHERE 1=1"
        params: list[Any] = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if channel:
            query += " AND channel = ?"
            params.append(channel)
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        rows = self.conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    @_locked
    def count_messages(self, *, status: str | None = None, channel: str | None = None) -> int:
        query = "SELECT COUNT(*) FROM messages WHERE 1=1"
        params: list[Any] = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if channel:
            query += " AND channel = ?"
            params.append(channel)
        return int(self.conn.execute(query, params).fetchone()[0])

    @_locked
    def due_messages(self, now: float, limit: int = 10) -> list[dict[str, Any]]:
        """Mensagens prontas para tentativa: queued ou retry com prazo vencido."""
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE status IN ('queued', 'retry') "
            "AND (next_attempt_at IS NULL OR next_attempt_at <= ?) "
            "ORDER BY created_at ASC LIMIT ?",
            (now, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    @_locked
    def recover_stale_sending(self, *, older_than_seconds: float = 300) -> int:
        """Recupera mensagens presas em 'sending' (crash durante o envio).

        Sem isto, uma mensagem que estava sendo enviada quando o processo
        caiu fica em 'sending' para sempre e nunca é retentada (A22).
        """
        cutoff = time.time() - older_than_seconds
        cursor = self.conn.execute(
            "UPDATE messages SET status = 'retry', next_attempt_at = ?, "
            "last_error = 'recuperada de sending após interrupção', "
            "updated_at = ? WHERE status = 'sending' AND updated_at <= ?",
            (time.time(), time.time(), cutoff),
        )
        self.conn.commit()
        return int(cursor.rowcount)

    @_locked
    def count_audit(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0])

    # -- templates ----------------------------------------------------------

    @_locked
    def get_template(self, name: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM templates WHERE name = ?", (name,)).fetchone()
        return dict(row) if row else None

    @_locked
    def list_templates(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM templates ORDER BY name").fetchall()
        return [dict(row) for row in rows]

    @_locked
    def upsert_template(
        self, *, name: str, channel: str, subject_template: str, body_template: str
    ) -> dict[str, Any]:
        now = time.time()
        self.conn.execute(
            "INSERT INTO templates "
            "(name, channel, subject_template, body_template, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(name) DO UPDATE SET channel=excluded.channel, "
            "subject_template=excluded.subject_template, "
            "body_template=excluded.body_template, "
            "updated_at=excluded.updated_at",
            (name, channel, subject_template, body_template, now, now),
        )
        self.conn.commit()
        row = self.get_template(name)
        if row is None:
            raise RuntimeError("modelo criado não encontrado no banco")
        return row

    @_locked
    def delete_template(self, name: str) -> bool:
        cursor = self.conn.execute("DELETE FROM templates WHERE name = ?", (name,))
        self.conn.commit()
        return cursor.rowcount > 0

    @_locked
    def close(self) -> None:
        self.conn.close()
